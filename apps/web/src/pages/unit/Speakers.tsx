import { Alert, Button, Group, Loader, Stack, Text, Title } from "@mantine/core";
import { useRef, useState } from "react";
import { useNameVoice, usePreparation, usePrepareMedia, useUnitMedia, useUnitSpeakers, useVoiceMatch } from "../../api/queries";
import type { MediaAnswer, SpeakerVoice, UnitSpeakers, VoiceMatch } from "../../api/types";
import { episodeCode } from "../../lib/episodes";
import { useOutletContext } from "react-router";
import type { UnitContext } from "../Unit";
import { VoiceCard } from "./VoiceCard";
import { VoiceFlow } from "./VoiceFlow";

/** Seconds of picture kept before and after a line, so its first and last word are not cut. */
const PAD = 0.2;

const reviewVideo = (unit: number) => `/api/units/${unit}/media/review.mp4`;

/** What stands where the Listen buttons would work: the video being made, or why there is none. */
export function NoVideo({ media, ask, asking }: { media: MediaAnswer; ask: () => void; asking: boolean }) {
  if (media.state === "queued" || media.state === "running") {
    return <Alert color="blue">The preview video is being prepared. Listen works when it is ready.</Alert>;
  }
  if (media.state === "absent" || media.state === "failed") {
    return (
      <Alert color={media.state === "failed" ? "red" : "blue"}>
        <Stack gap="xs" align="flex-start">
          <Text size="sm">
            {media.state === "failed"
              ? `The preview video could not be made. ${media.reason}`
              : "No preview video yet. Preparing it takes a few minutes of CPU and no model call."}
          </Text>
          <Button mih={44} loading={asking} onClick={ask}>
            Prepare video
          </Button>
        </Stack>
      </Alert>
    );
  }
  return <Alert color="gray">Listen is not available. {media.reason}</Alert>;
}

function Body({ unit, lang, page, match, busy, save, itemId, onContinue }: {
  unit: UnitContext["unit"];
  lang: string;
  page: UnitSpeakers;
  match: VoiceMatch | undefined;
  busy: boolean;
  save: (label: string, name: string | { unsure: true } | null) => void;
  itemId: number | null;
  onContinue: (() => void) | undefined;
}) {
  const unitId = unit.id;
  const media = useUnitMedia(unitId, page.track && page.voices.length > 0);
  const prepare = usePrepareMedia(unitId);
  const video = useRef<HTMLVideoElement>(null);
  const stopAt = useRef(0);
  const [playing, setPlaying] = useState(false);
  const [opened, setOpened] = useState<boolean | null>(null);
  const [all, setAll] = useState(false);
  // A card the admin is working on stays where it is, although the answer settles it.
  const [kept, setKept] = useState<ReadonlySet<string>>(new Set());

  if (!page.track) {
    return (
      <Alert color="blue">
        {page.enabled
          ? "No voices yet. They are found when the episode is translated with Detect speakers on."
          : "Detect speakers is off. Turn it on under Settings, then translate the episode to find who speaks."}
      </Alert>
    );
  }

  const ready = media.data?.state === "ready";
  const listen = ready
    ? (start: number, end: number, episode: number = unitId) => {
        const player = video.current;
        if (!player) return;
        // A sample of another episode plays from that episode's video, in the same player.
        const src = reviewVideo(episode);
        if (player.getAttribute("src") !== src) player.setAttribute("src", src);
        setPlaying(true);
        stopAt.current = end + PAD;
        player.currentTime = Math.max(0, start - PAD);
        // play() must stay inside the tap: iOS refuses it later.
        void player.play()?.catch(() => undefined);
      }
    : undefined;

  const unplaced = new Map((match?.unplaced ?? []).map((voice) => [voice.label, voice]));
  const shown = page.voices.filter((voice) => all || unplaced.has(voice.label) || kept.has(voice.label));
  // Nobody to ask about (no face was recognised, a cartoon): the voices are then the way to answer.
  const open = opened ?? (match !== undefined && (match.ask.length === 0 || !match.vectors) && unplaced.size > 0);
  const keep = (label: string) => setKept((before) => new Set(before).add(label));
  const card = (voice: SpeakerVoice) => (
    <VoiceCard
      key={voice.label}
      unitId={unitId}
      voice={voice}
      unplaced={unplaced.get(voice.label)}
      cast={page.cast}
      busy={busy}
      listen={listen}
      keep={() => keep(voice.label)}
      save={(name) => {
        keep(voice.label);
        save(voice.label, name);
      }}
    />
  );
  const code = unit.series ? episodeCode(unit.season, unit.episode) : unit.title;

  return (
    <>
      {!page.enabled && <Alert color="yellow">Detect speakers is off now, so these names are not given to a translation.</Alert>}
      {page.uncovered > 0.25 && (
        <Alert color="yellow">
          {Math.round(page.uncovered * 100)}% of the lines have no voice. The subtitle may not belong to this cut of the video.
        </Alert>
      )}
      {page.voices.length === 0 && <Alert color="blue">No voice was found in this episode.</Alert>}
      {media.data && !ready && <NoVideo media={media.data} asking={prepare.isPending} ask={() => prepare.mutate()} />}
      {(media.isError || prepare.isError) && <Alert color="red">{(prepare.error ?? media.error)?.message}</Alert>}
      {match?.track && (
        <VoiceFlow
          key={page.created_at}
          unitId={unitId}
          view={match}
          listen={listen}
          playing={playing}
          lang={lang}
          code={code}
          trackKey={String(page.created_at)}
          itemId={itemId}
          onContinue={onContinue}
        />
      )}
      {page.voices.length > 0 && (
        <Stack gap="md">
          <Group>
            <Button variant="default" mih={44} aria-expanded={open} onClick={() => setOpened(!open)}>
              {unplaced.size > 0 ? `Voices we couldn't place (${unplaced.size})` : "All voices"}
            </Button>
          </Group>
          {open && (
            <>
              {/* One list, so that a card keeps its place and its open panel whatever is answered on it. */}
              {shown.map(card)}
              {shown.length < page.voices.length && (
                <Group>
                  <Button variant="subtle" mih={44} onClick={() => setAll(true)}>
                    Show all {page.voices.length} voices
                  </Button>
                </Group>
              )}
            </>
          )}
        </Stack>
      )}
      {ready && (
        // One player for every Listen button. It is in the page before the first tap, and shows after it.
        <div
          style={{
            display: playing ? "block" : "none",
            position: "sticky",
            bottom: "max(0.5rem, env(safe-area-inset-bottom))",
            zIndex: 20,
          }}
        >
          <Group justify="flex-end">
            <Button
              variant="default"
              mih={44}
              onClick={() => {
                video.current?.pause();
                setPlaying(false);
              }}
            >
              Hide video
            </Button>
          </Group>
          <video
            ref={video}
            src={reviewVideo(unitId)}
            preload="metadata"
            playsInline
            controls
            aria-label="Preview video"
            style={{ display: "block", width: "100%", maxHeight: "min(220px, 22vh)", background: "#000" }}
            onTimeUpdate={(event) => {
              if (stopAt.current > 0 && event.currentTarget.currentTime >= stopAt.current) {
                stopAt.current = 0; // only once: after that the admin's own play button plays on
                event.currentTarget.pause();
              }
            }}
          />
        </div>
      )}
    </>
  );
}

/** Speakers tab (wireframe 3g, P22c3): who speaks in this episode, as one flow with an end. */
export function Speakers({ onContinue }: { onContinue?: () => void }) {
  const { unit, target } = useOutletContext<UnitContext>();
  // Which catalog item a translation is asked of (the flow ends in one).
  const preparation = usePreparation(unit.id, target?.lang ?? "");
  const speakers = useUnitSpeakers(unit.id);
  const match = useVoiceMatch(unit.id);
  const name = useNameVoice(unit.id);

  if (speakers.isPending) return <Loader size="sm" aria-label="Loading speakers" />;
  if (speakers.isError) return <Alert color="red">{speakers.error.message}</Alert>;

  return (
    <Stack gap="md">
      <Title order={3}>Speakers</Title>
      {(name.isError || match.isError) && <Alert color="red">{(name.error ?? match.error)?.message}</Alert>}
      <Body
        unit={unit}
        lang={target?.lang ?? ""}
        page={speakers.data}
        match={match.data}
        busy={name.isPending}
        itemId={preparation.data?.item_id ?? null}
        onContinue={onContinue}
        save={(label, value) => name.mutate({ label, name: value })}
      />
    </Stack>
  );
}
