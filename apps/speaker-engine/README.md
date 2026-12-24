# speaker-engine

An optional side container that finds **who speaks each cue** of a subtitle from the audio (P21a, FR-22, ADR-19) and, when it is
given the cast of the episode, **who each voice is** from the faces that speak while it does (P21b). Voices use pyannote on the
CPU; faces use MediaPipe and ArcFace on the CPU. It never sees subtitle text (only the media path and each cue's start and end),
makes no call to a language model and sends nothing out of the machine except the fetch of each actor's picture from TMDB's image
server (`image.tmdb.org`, the only host it will fetch from). The worker asks it over HTTP; with no engine set up the feature is off.

## Routes

- `GET /status` → `{"state": "ready" | "model_missing" | "unsupported", "reason", "pipeline_version", "faces", "faces_reason",
  "seconds_per_speech_second"}` (`pipeline_version`, `faces` and the speed are present when ready; the speed after the first
  analysis). `faces` says whether the face models are there; a machine that gains them gets another `pipeline_version`, so the
  worker makes new tracks.
- `POST /analyze` with `{"media_path": "/media/...", "cues": [{"n", "start", "end"}], "cast": [{"name", "actor", "photo_url"}]}`
  (`cast` is optional: the characters of the episode, a picture of each actor; a movie or a cartoon sends none) →
  `{"cues": [{"n", "label", "confidence"}], "clusters": [{"label", "cues", "seconds", "votes": {"Hal": 7}}], "uncovered",
  "duration", "pipeline_version", "faces_note", "embedding", "vectors": {"12": "<base64>"}}`. `vectors` is the voice of each cue
  of at least 0.5 s (little-endian float32, unit length, from the pipeline's own embedding model, which `embedding` names); the
  worker compares them to name lines by voice. They are biometric data: the engine keeps none. `votes` are the names the faces that moved their lips while the voice spoke
  were taken for (empty when no face was recognised); `faces_note` says why there are none. The worker, not the engine, decides
  whether a voice takes a name (`speaker_min_votes`, `speaker_min_share`). A request it refuses is a `400` with
  `{"error": "..."}`; labels are anonymous (`S1`, `S2`, ... in order of first appearance).

It has no login, so keep it on the compose network and do **not** publish its port.

## Setting it up

The engine never downloads a model; you put the files in a folder and mount it at `/models` (read-only). The layout:

```
<models dir>/
  pyannote/
    config.yaml
    segmentation/pytorch_model.bin
    embedding/pytorch_model.bin
  faces/                          (optional)
    face_landmarker.task
    w600k_r50.onnx
```

1. **Voices (pyannote 3.1).** You need a Hugging Face account; on the first two pages below press "Agree" on the conditions
   (the third is open). Then download:

   | File | From | Save as |
   |---|---|---|
   | `config.yaml` | <https://huggingface.co/pyannote/speaker-diarization-3.1> (Files tab) | `pyannote/config.yaml` |
   | `pytorch_model.bin` | <https://huggingface.co/pyannote/segmentation-3.0> (Files tab) | `pyannote/segmentation/pytorch_model.bin` |
   | `pytorch_model.bin` | <https://huggingface.co/pyannote/wespeaker-voxceleb-resnet34-LM> (Files tab) | `pyannote/embedding/pytorch_model.bin` |

   Then edit `pyannote/config.yaml` so that its two model entries are local paths (pyannote's offline use):

   ```yaml
   pipeline:
     params:
       segmentation: /models/pyannote/segmentation/pytorch_model.bin
       embedding: /models/pyannote/embedding/pytorch_model.bin
   ```

   (under `pipeline.params`; they read `pyannote/segmentation-3.0` and `pyannote/wespeaker-voxceleb-resnet34-LM` in the file you download, the rest stays).
   The pipeline version the engine reports is named after the `pyannote` folder, so keep that name.
2. **Faces (optional).** Without them the engine still separates voices, and every voice stays `S1`, `S2`... until you name it on
   the episode's page. For them, put two files in `faces/`:
   - `face_landmarker.task`: <https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task>
     (MediaPipe's face landmarker, Apache 2.0).
   - `w600k_r50.onnx` (ArcFace): unzip `w600k_r50.onnx` from <https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip>.
     Mind the licence: InsightFace's pretrained models are for non-commercial research and personal use.
3. **Add the service to your compose file.** It must see the media at the **same path** as the worker. With the worker at
   `/media/...`:

   ```yaml
   speaker-engine:
     image: ghcr.io/tamvcspk/llm-subtitle-translator-speaker-engine:latest
     restart: unless-stopped
     volumes:
       - ${MEDIA_ROOT:-/mnt/data}:/media:ro
       - ${SPEAKER_MODELS_DIR:-/opt/docker/speaker-engine/models}:/models:ro
   ```

   If the worker sees the media somewhere else (for example `/data/media/...`), mount the same folder at the same path and set
   `MEDIA_ROOT` to its root. If the worker shares a VPN container's network (`network_mode: service:...`), give the engine the
   same `network_mode` and use `http://127.0.0.1:8765`: it needs the internet only to fetch the actors' pictures from
   `image.tmdb.org`. Give it a CPU limit (`cpus`, and `SPEAKER_THREADS` to match) so that it does not starve the rest of the machine.
4. **Tell the worker.** In the console's Settings, enter `speaker_engine_url` (`http://speaker-engine:8765`, or
   `http://127.0.0.1:8765` as above). **Detect speakers** is on by default and works once `GET /api/speakers/status` says
   `ready`; until then Settings shows why. `GET /status` of the engine says which file it is still missing.

## Settings (environment)

| Variable | Default | |
|---|---|---|
| `MEDIA_ROOT` | `/media` | a media path outside it is refused |
| `SPEAKER_PIPELINE_DIR` | `/models/pyannote` | the folder with `config.yaml` |
| `SPEAKER_FACE_DIR` | `/models/faces` | the folder with the two face models |
| `SPEAKER_ENGINE_PORT` | `8765` | |
| `SPEAKER_THREADS` | torch's own | CPU threads for torch |
| `SPEAKER_MIN_SPEAKERS`, `SPEAKER_MAX_SPEAKERS` | unset | bounds on the voices of one episode; unset lets pyannote decide |

## How it works

Cues that start less than 1.5 s after the one before form one *batch*, padded by 0.5 s. Only the batches are diarized: they
are cut out of the audio, glued into one signal (so a voice keeps one identity over the whole episode, in one call) and the
segments found are mapped back to the episode's clock. A cue's voice is the one that holds most of its time. A cue no voice
covers has an empty label and counts toward `uncovered`; a large `uncovered` says the subtitle is not of this cut of the video.
Expect about 0.3 s of CPU per second of speech for the voices (about 6.5 minutes for a 22-minute episode on a 16-thread laptop).

Faces (when a cast is sent and the models are there): the video is read once, in order; a few frames of each cue are looked at.
MediaPipe finds the faces and the opening of each mouth, a face is followed through the frames of one cue, and ArcFace embeds it.
In each cue the face whose mouth moves most (and clearly more than the others) is the speaker. The faces of the whole episode are
grouped by likeness; a group of at least 8 faces that looks clearly like one actor's picture takes that character's name. Each
cue whose speaker has a name is one vote for the voice that speaks the cue. The numbers (`engine/naming.py`) are those the spike of
2026-12-17 measured on one series; another series may want others. Expect a few more minutes of CPU per episode.

## Tests

`python -m unittest discover -s apps/speaker-engine/tests -t apps/speaker-engine` (standard library only: the arithmetic, the
checks of a request, the routes, and the grouping, naming and voting of faces, with a fake diarizer and a fake face reader).
`engine/diarizer.py` (pyannote, torch, ffmpeg) and `engine/faces.py` (MediaPipe, ArcFace, OpenCV) are not covered by it: they
are run against a real episode on the homeserver, and the image has not been run yet. The face pins (`mediapipe`
0.10.21, `onnxruntime` 1.20.1) were checked with a `pip` dry-run for Python 3.12 (the first guess, `mediapipe` 0.10.14, does
not exist); whether the image builds is decided by the "Speaker engine image" workflow.
