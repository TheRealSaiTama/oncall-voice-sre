import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile } from "remotion";
import voice from "./voice.json";
import { Alert, Consent, Cue, Diagnose, End, Honest, Problem, Refuse, Results, Title, Verify } from "./Scenes";

export const FPS = 30;
const D = (voice as { durations: Record<string, number> }).durations;
const fr = (s: number) => Math.round(s * FPS);
const cue = (id: string, atSec: number): Cue => ({ id, at: fr(atSec), len: fr(D[id]) });

type Scene = { len: number; el: React.ReactNode; cues?: Cue[] };

function build(): Scene[] {
  const alertCues = [cue("a1", 0.6)];
  const diagCues = [cue("a2", 0.5)];
  const refuseCues = [cue("e1", 0.6), cue("a3", 0.6 + D.e1 + 0.5)];
  const consentCues = [cue("a4", 0.5), cue("e2", 0.5 + D.a4 + 0.5)];
  const verifyCues = [cue("a5", 1.6)];
  const diagLen = fr(D.a2 + 1.6), verifyLen = fr(1.6 + D.a5 + 1.6);
  return [
    { len: fr(4.2), el: <Title /> },
    { len: fr(5.6), el: <Problem /> },
    { len: fr(0.6 + D.a1 + 1.0), el: <Alert cues={alertCues} />, cues: alertCues },
    { len: diagLen, el: <Diagnose cues={diagCues} len={diagLen} />, cues: diagCues },
    { len: fr(0.6 + D.e1 + 0.5 + D.a3 + 1.2), el: <Refuse cues={refuseCues} />, cues: refuseCues },
    { len: fr(0.5 + D.a4 + 0.5 + D.e2 + 2.6), el: <Consent cues={consentCues} />, cues: consentCues },
    { len: verifyLen, el: <Verify cues={verifyCues} len={verifyLen} />, cues: verifyCues },
    { len: fr(8), el: <Results /> },
    { len: fr(7), el: <Honest /> },
    { len: fr(6), el: <End /> },
  ];
}

const SCENES = build();
export const DEMO_FRAMES = SCENES.reduce((a, s) => a + s.len, 0);

export const Demo: React.FC = () => {
  let at = 0;
  return (
    <AbsoluteFill style={{ background: "#0f3866" }}>
      {SCENES.map((s, i) => {
        const from = at; at += s.len;
        return (
          <Sequence key={i} from={from} durationInFrames={s.len}>
            {s.el}
            {(s.cues ?? []).map((c) => (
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
