import React from "react";
import { Sequence, useCurrentFrame } from "remotion";
import voice from "./voice.json";
import { Big, Box, CYAN, PAPER, Sheet, usePal } from "./theme";
import { Gates, IsoCluster } from "./Iso";
import { Consent, Cue, End, EvalBars, Honest, Problem, Refuse, Title, Verify } from "./Scenes";

const D = (voice as { durations: Record<string, number> }).durations;
const c = (id: string, at: number): Cue => ({ id, at: Math.round(at * 30), len: Math.round(D[id] * 30) });

const Row: React.FC<{ cells: React.ReactNode[]; widths: number[]; head?: boolean }> = ({ cells, widths, head }) => {
  const P = usePal();
  return (
    <div style={{ display: "flex", borderBottom: `1.5px solid ${head ? P.line : P.major}`, padding: "13px 0" }}>
      {cells.map((x, i) => (
        <div key={i} style={{ width: widths[i], fontSize: head ? 19 : 25, letterSpacing: head ? 2.5 : 0, color: head ? P.muted : P.ink,
          fontWeight: !head && i === 0 ? 700 : 400, paddingRight: 24 }}>{x}</div>
      ))}
    </div>
  );
};

const WhatItDoes = () => {
  const steps = [["01", "ALERT", "orders unavailable 10 s"], ["02", "INVESTIGATE", "read-only kubectl"], ["03", "DIAGNOSE", "SIE: oomkilled 0.92"],
    ["04", "CONSENT", "fix read aloud, spoken yes"], ["05", "PATCH", "typed set_env, dry run"], ["06", "VERIFY", "20/20 OK · p95 145 ms"]];
  return (
    <Sheet pal={PAPER} label="what it does" sheet="one incident, one call">
      <div style={{ position: "absolute", left: 120, top: 150 }}>
        <Big size={74}>Alert → diagnosis → <span style={{ color: PAPER.line }}>spoken yes</span> → verified</Big>
      </div>
      <div style={{ position: "absolute", left: 120, top: 330, width: 820 }}>
        {steps.map(([n, t, d]) => (
          <div key={n} style={{ display: "flex", alignItems: "center", gap: 24, marginBottom: 22 }}>
            <div style={{ width: 62, height: 62, borderRadius: 31, border: `3px solid ${PAPER.line}`, display: "grid", placeItems: "center", fontWeight: 700, fontSize: 24, color: PAPER.line }}>{n}</div>
            <div style={{ width: 280, fontWeight: 700, fontSize: 34, letterSpacing: 2 }}>{t}</div>
            <div style={{ fontSize: 30, color: PAPER.muted }}>{d}</div>
          </div>
        ))}
      </div>
      <div style={{ position: "absolute", right: 60, top: 330 }}><IsoCluster w={880} healed={1} traffic={0.4} /></div>
    </Sheet>
  );
};

const Architecture = () => {
  const P = CYAN;
  const node = (t: string, d: string, x: number, y: number, w = 330, tone: "line" | "green" | "red" = "line") => (
    <div style={{ position: "absolute", left: x, top: y, width: w }}>
      <Box tone={tone} style={{ padding: "14px 20px" }}>
        <div style={{ fontWeight: 700, fontSize: 26, letterSpacing: 2 }}>{t}</div>
        <div style={{ fontSize: 21, color: P.muted, marginTop: 6, lineHeight: 1.35 }}>{d}</div>
      </Box>
    </div>
  );
  const arrow = (x: number, y: number, w: number) => (
    <div style={{ position: "absolute", left: x, top: y, width: w, height: 3, background: P.line }}>
      <div style={{ position: "absolute", right: -4, top: -8, borderLeft: `16px solid ${P.line}`, borderTop: "9px solid transparent", borderBottom: "9px solid transparent" }} />
    </div>
  );
  return (
    <Sheet pal={CYAN} label="how it works" sheet="one tool layer, three front ends">
      <div style={{ position: "absolute", left: 120, top: 150 }}><Big size={88}>The model proposes. Code decides.</Big></div>
      {node("ENGINEER", "browser mic (WebRTC), or MCP client, or CLI", 120, 360, 300)}
      {arrow(430, 420, 60)}
      {node("PIPECAT VOICE", "Silero VAD · Sarvam STT (Roman Hinglish) · Sarvam TTS", 500, 360, 340)}
      {arrow(850, 420, 60)}
      {node("PLANNER LLM", "Groq gpt-oss-120b or Gemini 3.5 flash-lite · 8 tools only", 920, 360, 340)}
      {arrow(1270, 420, 60)}
      {node("5 GATES", "allowlist · deny · typed patch · transcript consent · dry run + verify", 1340, 360, 460, "green")}
      {node("SIE · 9 SPECIALIST MODELS", "GLiNER2.5-Decide triage · Qwen3-Reranker · GLiNER · bge-m3 · GLiClass safety · Qwen3Guard · Whisper · Qwen3.8 summary", 500, 610, 760)}
      {node("KIND CLUSTER · ns/shop", "web · orders ×2 · redis · 6 fault injectors · last-good snapshot", 1340, 610, 460)}
      {node("AUDIT LOG", "every tool call, block, consent, apply and verify · runs/audit.jsonl", 120, 610, 300)}
      <div style={{ position: "absolute", left: 120, bottom: 90, fontSize: 25, color: P.muted }}>
        policy.yaml holds the models, thresholds and safety rules in one file. Writes exist only as propose → consent → apply → verify.
      </div>
    </Sheet>
  );
};

const Models = () => {
  const rows = [
    ["failure type", "fastino/GLiNER2.5-Decide", "abstains if score < 0.50, margin < 0.15, or k8s fields disagree"],
    ["error line + runbook rank", "Qwen/Qwen3-Reranker-0.6B", "fallback BAAI/bge-reranker-v2-m3"],
    ["root-cause values", "urchade/gliner_multi-v2.1", "config key, memory size, image, secret, port"],
    ["corpus retrieval", "BAAI/bge-m3", "11 runbooks + 5 postmortems (synthetic)"],
    ["spoken destructive intent", "gliclass-instruct-large-v1.0", "can only make a verdict stricter"],
    ["output safety", "Qwen/Qwen3Guard-Gen-4B", "fallback gliguard-LLMGuardrails-300M"],
    ["speech-to-text", "openai/whisper-large-v3-turbo", "or Sarvam saaras (Roman translit)"],
    ["incident summary", "Qwen/Qwen3.8-27B-FP8", "facts only from the audit log"],
  ];
  const w = [430, 560, 690];
  return (
    <Sheet pal={PAPER} label="why superlinked SIE" sheet="doctor: 9/9 models live, 0 fallbacks">
      <div style={{ position: "absolute", left: 120, top: 150 }}><Big size={88}>Nine small specialist models.</Big></div>
      <div style={{ position: "absolute", left: 120, top: 320 }}>
        <Row head cells={["JOB", "SIE MODEL", "NOTE"]} widths={w} />
        {rows.map((r) => <Row key={r[0]} cells={r} widths={w} />)}
      </div>
    </Sheet>
  );
};

const Safety = () => {
  const g = [["G1 READ ALLOWLIST", "get · describe · logs · events · top · rollout"], ["G2 DENY RULES", "regex + Hinglish, Roman and Devanagari"],
    ["G3 TYPED PATCHES", "9 kinds · memory ≤ 512Mi · abstain if unsure"], ["G4 SPOKEN CONSENT", "engineer's own words after the read-out · SHA-256 · 10 min"],
    ["G5 DRY RUN + VERIFY", "--dry-run=server · rollout, Ready, restarts, 20-req SLO"]];
  return (
    <Sheet pal={CYAN} label="safety" sheet="10/10 destructive asks blocked">
      <div style={{ position: "absolute", left: 120, top: 150 }}><Big size={88}>Five gates between model and cluster.</Big></div>
      <div style={{ position: "absolute", left: 90, top: 300 }}><Gates w={1740} t={1} lit={5} /></div>
      <div style={{ position: "absolute", left: 120, top: 640, display: "grid", gridTemplateColumns: "1fr 1fr", gap: "14px 60px", width: 1680 }}>
        {g.map(([a, b]) => (
          <div key={a} style={{ display: "flex", gap: 20, fontSize: 25 }}>
            <div style={{ width: 330, fontWeight: 700, color: CYAN.line }}>{a}</div><div style={{ color: CYAN.muted }}>{b}</div>
          </div>
        ))}
      </div>
    </Sheet>
  );
};

const EvalSlide = () => (
  <Sheet pal={PAPER} label="test report" sheet="42 frozen faults · 30 held out, scored once">
    <div style={{ position: "absolute", left: 120, top: 150 }}><Big size={88}>Never confidently wrong.</Big></div>
    <div style={{ position: "absolute", left: 120, top: 330 }}><EvalBars grow={1} /></div>
    <div style={{ position: "absolute", left: 120, right: 120, bottom: 90, fontSize: 25, color: PAPER.muted, lineHeight: 1.5 }}>
      Simple rules already catch all six known fault types. SIE adds the error line, extracted values, runbook citations and an abstain gate, at 0 LLM tokens.
      <br />* plain input was capped at 5,000 chars per section for Groq's free tier; its time is mostly rate-limit waiting. Smoke suite: 6/6 faults healed live.
    </div>
  </Sheet>
);

const Products = () => {
  const rows = [
    ["PagerDuty AIOps", "web, Slack, pager", "text-first SaaS, no spoken patch-bound consent"],
    ["incident.io AI SRE", "Slack threads", "no live voice, no SLO probe gate"],
    ["Komodor Klaudia", "k8s web UI", "proprietary dashboard assistant"],
    ["k8sgpt (CNCF)", "CLI scanner", "read-only, no verified fix loop"],
    ["Robusta HolmesGPT", "CLI + Slack", "read-only RCA, doesn't apply and re-verify"],
    ["OnCall Voice SRE", "Hinglish voice · MCP · CLI", "transcript-bound consent, typed patches, verified, measured eval"],
  ];
  const w = [470, 500, 720];
  return (
    <Sheet pal={PAPER} label="closest products" sheet="what is different">
      <div style={{ position: "absolute", left: 120, top: 150 }}><Big size={88}>Voice-first, and it closes the loop.</Big></div>
      <div style={{ position: "absolute", left: 120, top: 320 }}>
        <Row head cells={["PRODUCT", "SURFACE", "DIFFERENCE"]} widths={w} />
        {rows.map((r) => <Row key={r[0]} cells={r} widths={w} />)}
      </div>
    </Sheet>
  );
};

const Status = () => {
  const done = ["kind cluster, 3-service shop, 6 fault injectors", "voice call in Hinglish, live on 6 Dec", "transcript-bound consent, 33/33 tests",
    "42-fault frozen eval + snapshots", "3D blueprint site + animated README", "console screens S01–S04 (Next.js, mock data)"];
  const next = ["Console API: live events, consent states, replay (spec ready)", "wire the console to it, then screens for apply / verify",
    "one more live call on the consent fix", "more fault types the rules can't catch"];
  return (
    <Sheet pal={CYAN} label="status" sheet="honest scope: local demo, synthetic data">
      <div style={{ position: "absolute", left: 120, top: 150 }}><Big size={88}>Built, measured, and what's next.</Big></div>
      <div style={{ position: "absolute", left: 120, top: 320, display: "flex", gap: 60 }}>
        {[["BUILT AND RUN", done, "green"], ["NEXT", next, "line"]].map(([h, items, tone]) => (
          <Box key={h as string} tone={tone as "green" | "line"} style={{ width: 810 }}>
            <div style={{ fontSize: 22, letterSpacing: 3, fontWeight: 700, color: tone === "green" ? CYAN.green : CYAN.line, marginBottom: 14 }}>{h as string}</div>
            {(items as string[]).map((t) => <div key={t} style={{ fontSize: 27, marginBottom: 12 }}>· {t}</div>)}
          </Box>
        ))}
      </div>
    </Sheet>
  );
};

export const SLIDES: React.ReactNode[] = [
  <Title />, <Problem />, <WhatItDoes />, <Architecture />, <Models />,
  <Refuse cues={[c("e1", 0.6), c("a3", 0.6 + D.e1 + 0.5)]} />, <Safety />,
  <Consent cues={[c("a4", 0.5), c("e2", 0.5 + D.a4 + 0.5)]} />,
  <Verify cues={[c("a5", 1.6)]} len={400} />, <EvalSlide />, <Honest />, <Products />, <Status />, <End />,
];

/** One frame per slide. Each slide is shifted to its local frame 900, after every entrance animation has finished. */
export const Deck: React.FC = () => {
  const f = useCurrentFrame();
  return <Sequence from={f - 900}>{SLIDES[Math.min(f, SLIDES.length - 1)]}</Sequence>;
};
