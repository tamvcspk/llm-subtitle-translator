"""Spike: how well does few-shot voice enrollment name lines and voices? Measurement only, nothing is written back.

Two steps, both read-only:

1. ``export`` (where the database is; standard library only) writes the tracks, the faces' votes and the admin's per-line
   names of some episodes to JSON.
2. ``measure`` (in the speaker-engine image: numpy, torch, pyannote, ffmpeg) embeds every cue with the pipeline's own
   embedding model, takes reference vectors per actor and reports how often they name a line or a voice right.

    python voice_enroll.py export /state/app.db 4 2 3 > export.json     # the first track is the one to enroll from
    python voice_enroll.py measure export.json --model /models/pyannote/embedding/pytorch_model.bin
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import subprocess
import sys
import time
from collections import Counter, defaultdict
from random import Random

SAMPLE_RATE = 16000
MIN_EMBED_SECONDS = 0.5  # shorter than this the model answers nothing useful
MIN_SAMPLE_SECONDS = 1.5  # a reference sample is at least this long ...
MIN_SAMPLE_SHARE = 0.8  # ... and this much of the cue is the one voice
MIN_VOTES, MIN_SHARE = 2, 0.5  # the worker's defaults for a name from faces
STAMP = re.compile(r"(\d+):(\d\d):(\d\d)[,.](\d+)\s*-->\s*(\d+):(\d\d):(\d\d)[,.](\d+)")


def export(database: str, track_ids: list[int]) -> dict:
    db = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    episodes = []
    for track_id in track_ids:
        unit_id, sha, cues, clusters = db.execute(
            "SELECT unit_id, source_sha256, cues_json, clusters_json FROM speaker_tracks WHERE id = ?", (track_id,)
        ).fetchone()
        season, episode, video, source = db.execute(
            "SELECT season, episode, video_path, source_path FROM units WHERE id = ?", (unit_id,)
        ).fetchone()
        truth = dict(db.execute("SELECT n, name FROM speaker_cue_names WHERE track_id = ? AND name <> ''", (track_id,)))
        episodes.append({
            "name": f"S{season:02d}E{episode:02d}", "video": video, "source": source, "source_sha256": sha,
            "cues": json.loads(cues), "clusters": json.loads(clusters), "truth": truth,
        })
    return {"episodes": episodes}


def face_name(votes: list) -> str:
    ranked = sorted(((n, c) for n, c in votes if n and c > 0), key=lambda v: -v[1])
    if not ranked or (len(ranked) > 1 and ranked[1][1] == ranked[0][1]):
        return ""
    total = sum(c for _, c in ranked)
    return ranked[0][0] if ranked[0][1] >= MIN_VOTES and ranked[0][1] / total >= MIN_SHARE else ""


def parse_srt(text: str) -> dict[int, tuple[float, float, str]]:
    """``{cue number in file order, from 1: (start, end, text)}``, the numbering a track uses."""
    cues: dict[int, tuple[float, float, str]] = {}
    for block in re.split(r"\r?\n\s*\r?\n", text.lstrip("﻿").strip()):
        lines = block.splitlines()
        for i, line in enumerate(lines):
            found = STAMP.search(line)
            if found:
                h1, m1, s1, f1, h2, m2, s2, f2 = found.groups()
                start = int(h1) * 3600 + int(m1) * 60 + float(f"{s1}.{f1}")
                end = int(h2) * 3600 + int(m2) * 60 + float(f"{s2}.{f2}")
                cues[len(cues) + 1] = (start, end, "\n".join(lines[i + 1:]))
                break
    return cues


def two_speakers(text: str) -> bool:
    return sum(1 for line in text.splitlines() if line.lstrip().startswith("-")) >= 2


# -- the measurement (numpy only below) -----------------------------------------------------------------------------------------
def unit(v):
    import numpy as np

    return v / (np.linalg.norm(v) + 1e-9)


def pick(vectors: list, k: int, how: str) -> list:
    """Up to ``k`` reference vectors of one actor. ``top``: the closest to the actor's mean. ``diverse``: the closest one,
    then each time the one least like those already taken, out of the 70% closest to the mean (the rest may be mistakes)."""
    import numpy as np

    matrix = np.stack(vectors)
    score = matrix @ unit(matrix.mean(0))
    order = [int(i) for i in np.argsort(-score)]
    if how == "top":
        return [matrix[i] for i in order[:k]]
    pool = order[: max(k, int(round(len(order) * 0.7)))]
    taken = [pool[0]]
    while len(taken) < min(k, len(pool)):
        rest = [i for i in pool if i not in taken]
        taken.append(min(rest, key=lambda i: max(float(matrix[i] @ matrix[j]) for j in taken)))
    return [matrix[i] for i in taken]


def references(pool: dict, strategy: tuple[str, int]) -> dict:
    """``strategy``: ``("mean", 0)`` is one averaged vector per actor, else ``(top|diverse, k)`` kept apart."""
    import numpy as np

    how, k = strategy
    if how == "mean":
        return {name: [unit(np.stack(v).mean(0))] for name, v in pool.items() if v}
    return {name: pick(v, k, how) for name, v in pool.items() if v}


def nearest(vector, refs: dict) -> tuple[str, float, float]:
    """The actor, the similarity, and the lead over the second actor."""
    scores = sorted(((max(float(vector @ r) for r in rs), name) for name, rs in refs.items()), reverse=True)
    if not scores:
        return "", 0.0, 0.0
    return scores[0][1], scores[0][0], scores[0][0] - (scores[1][0] if len(scores) > 1 else 0.0)


STRATEGIES = [("mean", 0), ("top", 1), ("top", 3), ("top", 8), ("diverse", 3), ("diverse", 5), ("diverse", 8)]


def embed_episode(episode: dict, model) -> None:
    import numpy as np
    import torch

    with open(episode["source"], "rb") as handle:
        data = handle.read()
    if hashlib.sha256(data).hexdigest() != episode["source_sha256"]:
        sys.exit(f"{episode['name']}: the source subtitle is not the one the track was made from")
    spans = parse_srt(data.decode("utf-8-sig", errors="replace"))
    command = ["ffmpeg", "-nostdin", "-v", "error", "-i", episode["video"], "-map", "0:a:0", "-ac", "1", "-ar",
               str(SAMPLE_RATE), "-f", "f32le", "-"]
    audio = np.frombuffer(subprocess.run(command, capture_output=True, check=True).stdout, dtype=np.float32)
    clusters = {label: (votes, face_name(votes)) for label, _, _, votes in episode["clusters"]}
    lines = []
    for n, label, share in episode["cues"]:
        if n not in spans:
            continue
        start, end, text = spans[n]
        clip = audio[int(start * SAMPLE_RATE):int(end * SAMPLE_RATE)]
        if len(clip) < MIN_EMBED_SECONDS * SAMPLE_RATE:
            continue
        with torch.inference_mode():
            vector = np.asarray(model(torch.from_numpy(clip.copy())[None, None, :]))[0]
        if not np.isfinite(vector).all():
            continue
        lines.append({
            "n": n, "label": label, "seconds": end - start, "vector": unit(vector), "face": clusters.get(label, ([], ""))[1],
            "clean": end - start >= MIN_SAMPLE_SECONDS and share >= MIN_SAMPLE_SHARE and not two_speakers(text),
        })
    episode["lines"] = lines
    episode["truth"] = {int(n): name for n, name in episode["truth"].items()}


def face_pool(episode: dict) -> dict:
    """Reference candidates nobody had to confirm: clean lines of voices the faces named (lines the admin named stay out)."""
    pool = defaultdict(list)
    for line in episode["lines"]:
        if line["clean"] and line["face"] and line["n"] not in episode["truth"]:
            pool[line["face"]].append(line["vector"])
    return pool


def score(pairs: list) -> str:
    if not pairs:
        return "-"
    right = sum(1 for want, got in pairs if want == got)
    return f"{right}/{len(pairs)} ({100 * right / len(pairs):.0f}%)"


def report_lines(first: dict) -> None:
    truth = first["truth"]
    tested = [line for line in first["lines"] if line["n"] in truth]
    pool = face_pool(first)
    print(f"\n== 1. The admin's {len(tested)} named lines of {first['name']} ==")
    print("lines per actor:", dict(Counter(truth[line["n"]] for line in tested)))
    print("face-named samples per actor:", {name: len(v) for name, v in sorted(pool.items(), key=lambda i: -len(i[1]))})
    print("today (the name of the line's voice):", score([(truth[x["n"]], x["face"]) for x in tested]))
    for strategy in STRATEGIES:
        refs = references(pool, strategy)
        answers = [(truth[x["n"]], nearest(x["vector"], refs)[0], x["seconds"]) for x in tested]
        covered = [(w, g) for w, g, _ in answers if w in refs]
        print(f"  {strategy[0]:>7} {strategy[1] or '':<2} all {score([(w, g) for w, g, _ in answers])}"
              f" | actors with samples {score(covered)}"
              f" | >=1.5s {score([(w, g) for w, g, s in answers if s >= 1.5])}"
              f" | <1.5s {score([(w, g) for w, g, s in answers if s < 1.5])}")
    # The same lines with the admin's own names as samples, leaving the tested line out: what confirmed samples can do.
    for strategy in (("mean", 0), ("diverse", 5)):
        pairs = []
        for x in tested:
            own = defaultdict(list)
            for other in tested:
                if other is not x:
                    own[truth[other["n"]]].append(other["vector"])
            pairs.append((truth[x["n"]], nearest(x["vector"], references(own, strategy))[0]))
        print(f"  confirmed samples, leave one out, {strategy[0]} {strategy[1] or ''}: {score(pairs)}")


def report_voices(first: dict, others: list) -> None:
    import numpy as np

    pool = face_pool(first)
    for line in first["lines"]:
        if line["n"] in first["truth"]:
            pool[first["truth"][line["n"]]].append(line["vector"])
    print(f"\n== 2. Samples from {first['name']}, voices of other episodes against what their faces say ==")
    for strategy in STRATEGIES:
        refs = references(pool, strategy)
        parts = []
        for episode in others:
            pairs = []
            for label, lines in voices_of(episode).items():
                face = lines[0]["face"]
                if face in refs:
                    pairs.append((face, nearest(unit(np.stack([x["vector"] for x in lines]).mean(0)), refs)[0]))
            parts.append(f"{episode['name']} {score(pairs)}")
        print(f"  {strategy[0]:>7} {strategy[1] or '':<2} " + " | ".join(parts))
    refs = references(pool, ("diverse", 5))
    print("\n== 3. Voices with no face name: what enrollment would say (check by ear) ==")
    for episode in others:
        for label, lines in sorted(voices_of(episode).items(), key=lambda i: -len(i[1])):
            if lines[0]["face"]:
                continue
            name, similarity, lead = nearest(unit(np.stack([x["vector"] for x in lines]).mean(0)), refs)
            cues = [x["n"] for x in sorted(lines, key=lambda x: -x["seconds"])[:3]]
            print(f"  {episode['name']} {label:<4} {len(lines):>3} lines -> {name:<10} similarity {similarity:.2f} lead {lead:.2f}"
                  f"  cues {cues}")


def report_purity(first: dict) -> None:
    """Are the samples the faces gave really one person each? And where do the wrong answers go?"""
    pool = face_pool(first)
    print("\n== 4. Do the face-named samples sound like their actor? (each against the rest of all pools) ==")
    for name, vectors in sorted(pool.items(), key=lambda i: -len(i[1])):
        answers = Counter()
        for i, vector in enumerate(vectors):
            rest = {n: (v if n != name else v[:i] + v[i + 1:]) for n, v in pool.items()}
            answers[nearest(vector, references(rest, ("mean", 0)))[0]] += 1
        print(f"  {name:<14} {len(vectors):>3} samples, nearest: {dict(answers.most_common(4))}")
    truth = first["truth"]
    tested = [x for x in first["lines"] if x["n"] in truth]
    print("voices the named lines belong to:", dict(Counter((x["label"], x["face"]) for x in tested)))
    refs = references(pool, ("mean", 0))
    print("wrong answers with the mean:", dict(Counter((truth[x["n"]], nearest(x["vector"], refs)[0]) for x in tested)))


def report_shots(first: dict, rounds: int = 50) -> None:
    """The admin confirms k lines of each actor in this scene; the other lines are matched against those alone, and against
    those plus the faces' samples for the actors the admin did not touch. Random choice of the k, averaged over ``rounds``."""
    truth = first["truth"]
    tested = [x for x in first["lines"] if x["n"] in truth]
    by_actor = defaultdict(list)
    for x in tested:
        by_actor[truth[x["n"]]].append(x)
    print(f"\n== 5. k confirmed lines per actor, the rest matched ({rounds} random choices) ==")
    others = {name: v for name, v in face_pool(first).items() if name not in by_actor}
    for k in (1, 2, 3, 5, 8):
        random = Random(k)
        alone, mixed, total = 0, 0, 0
        for _ in range(rounds):
            taken = {name: random.sample(lines, min(k, len(lines) - 1)) for name, lines in by_actor.items()}
            used = {x["n"] for lines in taken.values() for x in lines}
            own = {name: [x["vector"] for x in lines] for name, lines in taken.items() if lines}
            refs, wide = references(own, ("mean", 0)), references({**others, **own}, ("mean", 0))
            for x in tested:
                if x["n"] not in used:
                    total += 1
                    alone += nearest(x["vector"], refs)[0] == truth[x["n"]]
                    mixed += nearest(x["vector"], wide)[0] == truth[x["n"]]
        print(f"  k={k}: among the scene's actors {100 * alone / total:.0f}%, among everyone {100 * mixed / total:.0f}%")


def confirmed(episode: dict) -> dict:
    """``{actor: vectors}`` of the lines the admin named in this episode, and nothing from the faces."""
    pool = defaultdict(list)
    for line in episode["lines"]:
        if line["n"] in episode["truth"]:
            pool[episode["truth"][line["n"]]].append(line["vector"])
    return pool


def report_transfer(first: dict, others: list, rounds: int = 50) -> None:
    """Confirmed lines of ``first`` as the only samples, scored on the lines the admin named in another episode."""
    source = confirmed(first)
    for episode in others:
        truth = episode["truth"]
        tested = [x for x in episode["lines"] if x["n"] in truth]
        if not tested:
            continue
        cast = {truth[x["n"]] for x in tested}
        print(f"\n== 6. Confirmed samples of {first['name']} -> the {len(tested)} named lines of {episode['name']} ==")
        print("lines per actor:", dict(Counter(truth[x["n"]] for x in tested)))
        print("samples per actor:", {name: len(source.get(name, [])) for name in sorted(cast)})
        print("today (the name of the line's voice):", score([(truth[x["n"]], x["face"]) for x in tested]))
        for scope, pool in (("among everyone", source), ("among the episode's actors", {n: v for n, v in source.items() if n in cast})):
            for strategy in (("mean", 0), ("top", 8), ("diverse", 8)):
                refs = references(pool, strategy)
                answers = [(truth[x["n"]], nearest(x["vector"], refs)[0], x["seconds"]) for x in tested]
                print(f"  {scope}, {strategy[0]} {strategy[1] or ''}: all {score([(w, g) for w, g, _ in answers])}"
                      f" | >=1.5s {score([(w, g) for w, g, s in answers if s >= 1.5])}")
        refs = references({n: v for n, v in source.items() if n in cast}, ("mean", 0))
        wrong = Counter((truth[x["n"]], nearest(x["vector"], refs)[0]) for x in tested)
        print("  wrong (said, got), episode's actors, mean:", {k: v for k, v in wrong.items() if k[0] != k[1]})
        by_actor = defaultdict(list)
        for x in tested:
            by_actor[truth[x["n"]]].append(x)
        for k in (0, 1, 2, 3):
            random = Random(k)
            right, total = 0, 0
            for _ in range(rounds):
                taken = {name: random.sample(lines, min(k, len(lines) - 1)) for name, lines in by_actor.items()}
                used = {x["n"] for lines in taken.values() for x in lines}
                pool = {n: source.get(n, []) + [x["vector"] for x in taken[n]] for n in cast}
                refs = references({n: v for n, v in pool.items() if v}, ("mean", 0))
                for x in tested:
                    if x["n"] not in used:
                        total += 1
                        right += nearest(x["vector"], refs)[0] == truth[x["n"]]
            print(f"  plus k={k} confirmed lines of {episode['name']} per actor: {100 * right / total:.0f}%")
            alone, count = 0, 0
            for _ in range(rounds if k else 0):
                taken = {name: random.sample(lines, min(k, len(lines) - 1)) for name, lines in by_actor.items()}
                used = {x["n"] for lines in taken.values() for x in lines}
                refs = references({n: [x["vector"] for x in v] for n, v in taken.items() if v}, ("mean", 0))
                for x in tested:
                    if x["n"] not in used:
                        count += 1
                        alone += nearest(x["vector"], refs)[0] == truth[x["n"]]
            if count:
                print(f"       only those k={k} lines, no sample of {first['name']}: {100 * alone / count:.0f}%")


def voices_of(episode: dict) -> dict:
    voices = defaultdict(list)
    for line in episode["lines"]:
        if line["label"]:
            voices[line["label"]].append(line)
    return voices


def measure(path: str, model_path: str, threads: int) -> None:
    import torch
    from pyannote.audio.pipelines.speaker_verification import PretrainedSpeakerEmbedding

    torch.set_num_threads(threads)
    with open(path, encoding="utf-8") as handle:
        episodes = json.load(handle)["episodes"]
    model = PretrainedSpeakerEmbedding(model_path)
    for episode in episodes:
        started = time.time()
        embed_episode(episode, model)
        print(f"{episode['name']}: {len(episode['lines'])} cues embedded in {time.time() - started:.0f} s", flush=True)
    report_lines(episodes[0])
    report_voices(episodes[0], episodes[1:])
    report_purity(episodes[0])
    report_shots(episodes[0])
    report_transfer(episodes[0], episodes[1:])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    out = commands.add_parser("export")
    out.add_argument("database")
    out.add_argument("tracks", type=int, nargs="+")
    run = commands.add_parser("measure")
    run.add_argument("export")
    run.add_argument("--model", required=True)
    run.add_argument("--threads", type=int, default=3)
    args = parser.parse_args()
    if args.command == "export":
        json.dump(export(args.database, args.tracks), sys.stdout)
    else:
        measure(args.export, args.model, args.threads)


if __name__ == "__main__":
    main()
