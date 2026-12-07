import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile } from "remotion";
import voice from "./voice.json";
import { Alert, Consent, Cue, Diagnose, End, Honest, Problem, Refuse, Results, Stack, Title, Verify } from "./Scenes";

export const FPS = 30;
const D = (voice as { durations: Record<string, number> }).durations;
const fr = (s: number) => Math.round(s * FPS);
const GAP = 0.35;            // seconds of silence between two lines in the same scene

/** Lines in a scene play back to back with a short gap. Times come from the real clip lengths in voice.json. */
function lay(lead: number, ids: string[]): { cues: Cue[]; end: number } {
  let t = lead;
  const cues = ids.map((id, i) => {
    if (i) t += GAP;
    const c = { id, at: fr(t), len: fr(D[id]) };
    t += D[id];
    return c;
  });
  return { cues, end: t };
}

type Plan = { lead: number; tail: number; ids: string[]; el: (cues: Cue[], len: number) => React.ReactNode };
const PLAN: Plan[] = [
  { lead: 0.4, tail: 0.6, ids: ["n1"], el: (c) => <Title cues={c} /> },
  { lead: 0.3, tail: 0.7, ids: ["n2"], el: (c) => <Problem cues={c} /> },
  { lead: 0.3, tail: 0.6, ids: ["n3", "a1"], el: (c) => <Alert cues={c} /> },
  { lead: 0.3, tail: 0.7, ids: ["n4", "a2"], el: (c, len) => <Diagnose cues={c} len={len} /> },
  { lead: 0.3, tail: 0.8, ids: ["n5"], el: (c) => <Stack cues={c} /> },
  { lead: 0.5, tail: 0.6, ids: ["e1", "a3", "n6"], el: (c) => <Refuse cues={c} /> },
  { lead: 0.4, tail: 0.6, ids: ["a4", "e2", "n7"], el: (c) => <Consent cues={c} /> },
  { lead: 0.3, tail: 0.8, ids: ["n8", "a5"], el: (c, len) => <Verify cues={c} len={len} /> },
  { lead: 0.3, tail: 1.0, ids: ["n9"], el: (c) => <Results cues={c} /> },
  { lead: 0.3, tail: 1.2, ids: ["n10"], el: (c) => <Honest cues={c} /> },
  { lead: 0.3, tail: 2.0, ids: ["n11"], el: (c) => <End cues={c} /> },
];

const SCENES = PLAN.map((s) => {
  const { cues, end } = lay(s.lead, s.ids);
  const len = fr(end + s.tail);
  return { len, cues, node: s.el(cues, len) };
});
export const DEMO_FRAMES = SCENES.reduce((a, s) => a + s.len, 0);

export const Demo: React.FC = () => {
  let at = 0;
  return (
    <AbsoluteFill style={{ background: "#0f3866" }}>
      {SCENES.map((s, i) => {
        const from = at; at += s.len;
        return (
          <Sequence key={i} from={from} durationInFrames={s.len}>
            {s.node}
            {s.cues.map((c) => (
              <Sequence key={c.id} from={c.at} durationInFrames={c.len + 2}>
                <Audio src={staticFile(`voice/${c.id}.wav`)} />
              </Sequence>
            ))}
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};