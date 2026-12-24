import { Alert, Button, Group, Loader, Stack, Text, Title } from "@mantine/core";
import { useRef, useState } from "react";
import { useNameVoice, usePrepareMedia, useUnitMedia, useUnitSpeakers } from "../../api/queries";
import type { MediaAnswer, SpeakerVoice, UnitSpeakers } from "../../api/types";
import { useOutletContext } from "react-router";
import type { UnitContext } from "../Unit";
import { VoiceCard } from "./VoiceCard";
import { VoiceMatch } from "./VoiceMatch";

/** Seconds of picture kept before and after a line, so its first and last word are not cut. */
const PAD = 0.2;

/** A voice nobody has to look at: the faces were sure, or the admin already answered. */
function settled(voice: SpeakerVoice): boolean {
  return voice.auto_name !== "" || voice.manual !== null || voice.unsure || voice.split > 0;
}

/** `9 voices named automatically · 2 answered by you` for the line that holds the settled ones. */
function summary(voices: SpeakerVoice[]): string {
  const answered = voices.filter((voice) => voice.manual !== null || voice.unsure || voice.split > 0).length;
  const faces = voices.length - answered;
  const parts = [];
  if (faces > 0) parts.push(`${faces} ${faces === 1 ? "voice" : "voices"} named automatically`);
  if (answered > 0) parts.push(`${answered} answered by you`);
  return parts.join(" · ");
}

/** What stands where the Listen buttons would work: the video being made, or why there is none. */
function NoVideo({ media, ask, asking }: { media: MediaAnswer; ask: () => void; asking: boolean }) {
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

function Body({ unitId, page, busy, save }: { unitId: number; page: UnitSpeakers; busy: boolean; save: (label: string, name: string | { unsure: true } | null) => void }) {
  const media = useUnitMedia(unitId, page.track && page.voices.length > 0);
  const prepare = usePrepareMedia(unitId);
  const video = useRef<HTMLVideoElement>(null);
  const stopAt = useRef(0);
  const [playing, setPlaying] = useState(false);
  const [review, setReview] = useState(false);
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
    ? (start: number, end: number) => {
        const player = video.current;
        if (!player) return;
        setPlaying(true);
        stopAt.current = end + PAD;
        player.currentTime = Math.max(0, start - PAD);
        // play() must stay inside the tap: iOS refuses it later.
        void player.play()?.catch(() => undefined);
      }
    : undefined;

  const done = page.voices.filter((voice) => settled(voice) && !kept.has(voice.label));
  const keep = (label: string) => setKept((before) => new Set(before).add(label));
  const card = (voice: SpeakerVoice) => (
    <VoiceCard
      key={voice.label}
      unitId={unitId}
      voice={voice}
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
      <VoiceMatch unitId={unitId} listen={listen} />
      {/* One list, so that a card keeps its place and its open panel whatever is answered on it. */}
      {page.voices.filter((voice) => review || !done.includes(voice)).map(card)}
      {done.length > 0 && (
        <Group justify="space-between" wrap="wrap" gap="xs">
          <Text size="sm">{summary(done)}</Text>
          <Button variant="default" mih={44} aria-expanded={review} onClick={() => setReview(!review)}>
            {review ? "Hide" : "Review"}
          </Button>
        </Group>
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
            src={`/api/units/${unitId}/media/review.mp4`}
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

/** Speakers tab (wireframe 3f, P22c): who speaks in this episode, and what a translation calls each voice. */
export function Speakers() {
  const { unit } = useOutletContext<UnitContext>();
  const speakers = useUnitSpeakers(unit.id);
  const name = useNameVoice(unit.id);

  if (speakers.isPending) return <Loader size="sm" aria-label="Loading speakers" />;
  if (speakers.isError) return <Alert color="red">{speakers.error.message}</Alert>;

  return (
    <Stack gap="md">
      <Title order={3}>Speakers</Title>
      <Text size="sm" c="dimmed">
        A name given here is used the next time this episode is translated. A translation already made is not marked Stale; use Retranslate to
        apply it.
      </Text>
      {name.isError && <Alert color="red">{name.error.message}</Alert>}
      <Body unitId={unit.id} page={speakers.data} busy={name.isPending} save={(label, value) => name.mutate({ label, name: value })} />
    </Stack>
  );
}
