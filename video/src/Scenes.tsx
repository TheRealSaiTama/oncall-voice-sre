import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import script from "./script.json";
import { Big, Box, CYAN, In, PAPER, Sheet, Stamp, clamp, prog, usePal, COND } from "./theme";
import { Gates, IsoCluster } from "./Iso";

type Line = { id: string; who: "narrator" | "agent" | "engineer"; lang: string; tts: string; text: string; en?: string };
/** Every spoken line, from src/script.json (the same file make_voice.py reads). */
export const LINES: Record<string, Line> = Object.fromEntries(
  (script.lines as unknown as Line[]).map((l) => [l.id, l]),
);

export type Cue = { id: string; at: number; len: number };   // frames, relative to the scene

const find = (cues: Cue[] | undefined, id: string, fallback: Cue): Cue => (cues ?? []).find((c) => c.id === id) ?? fallback;
/** The frame at fraction u of a spoken line, so visuals land on the words that name them. */
const atU = (c: Cue, u: number) => c.at + Math.round(c.len * u);

/** Splits narration into subtitle-sized pieces: sentences first, then commas for long ones. */
const chunks = (text: string): string[] => {
  const out: string[] = [];
  for (const s of text.split(/(?<=[.!?:])\s+(?=[A-Z0-9])/)) {
    if (s.length <= 90) { out.push(s); continue; }
    let cur = "";
    for (const piece of s.split(/(?<=,)\s+/)) {
      if (cur && (cur + " " + piece).length > 90) { out.push(cur); cur = piece; }
      else cur = cur ? cur + " " + piece : piece;
    }
    if (cur) out.push(cur);
  }
  return out;
};

/** Subtitles for the current line: narration as a plain subtitle, call lines as the call transcript. */
export const Caption: React.FC<{ cues: Cue[]; bottom?: number }> = ({ cues, bottom = 80 }) => {
  const f = useCurrentFrame();
  const P = usePal();
  const cur = [...cues].reverse().find((c) => f >= c.at);
  const line = cur ? LINES[cur.id] : undefined;
  if (!cur || !line) return null;
  const o = prog(f, cur.at, cur.at + 6);
  if (line.who === "narrator") {
    if (f > cur.at + cur.len + 8) return null;
    const parts = chunks(line.text);
    const total = parts.reduce((a, p) => a + p.length, 0);
    const u = (f - cur.at) / Math.max(1, cur.len);
    let acc = 0, shown = parts[parts.length - 1];
    for (const p of parts) { acc += p.length; if (u <= acc / total) { shown = p; break; } }
    return (
      <div style={{ position: "absolute", left: 140, right: 140, bottom, display: "flex", justifyContent: "center", opacity: o }}>
        <div style={{ background: P.bg, border: `2px solid ${P.line}`, padding: "12px 30px", fontSize: 32, lineHeight: 1.35,
          textAlign: "center", color: P.ink, maxWidth: 1560 }}>{shown}</div>
      </div>
    );
  }
  const talking = f < cur.at + cur.len;
  const eng = line.who === "engineer";
  return (
    <div style={{ position: "absolute", left: 120, right: 120, bottom, display: "flex", gap: 26, alignItems: "stretch", opacity: o }}>
      <div style={{ width: 210, border: `2.4px solid ${eng ? P.line : P.muted}`, background: eng ? P.line : P.bg, color: eng ? P.bg : P.ink,
        display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", gap: 10 }}>
        <div style={{ fontSize: 19, letterSpacing: 3, fontWeight: 700 }}>{eng ? "ENGINEER" : "AGENT"}</div>
        <div style={{ display: "flex", gap: 5, alignItems: "center", height: 40 }}>
          {Array.from({ length: 13 }, (_, i) => {
            const h = talking ? 8 + 30 * Math.abs(Math.sin(f / 3.1 + i * 1.7) * Math.cos(f / 7 + i)) : 6;
            return <div key={i} style={{ width: 5, height: h, background: eng ? P.bg : P.line }} />;
          })}
        </div>
      </div>
      <div style={{ flex: 1, background: P.bg, border: `2.4px solid ${P.line}`, padding: "18px 28px" }}>
        <div style={{ fontSize: 36, fontWeight: 700, lineHeight: 1.25, color: P.ink }}>“{line.text}”</div>
        {line.en && <div style={{ fontSize: 22, color: P.muted, marginTop: 8 }}>{line.en}</div>}
      </div>
    </div>
  );
};

const Tick: React.FC<{ on: number; label: string; detail?: string }> = ({ on, label, detail }) => {
  const P = usePal();
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 20, opacity: 0.35 + 0.65 * on, marginBottom: 18 }}>
      <div style={{ width: 44, height: 44, border: `3px solid ${on > 0.5 ? P.green : P.line}`, display: "grid", placeItems: "center", fontSize: 30, color: P.green, fontWeight: 700 }}>
        {on > 0.5 ? "✓" : ""}
      </div>
      <div style={{ fontSize: 32, fontWeight: 700 }}>{label}</div>
      {detail && <div style={{ fontSize: 26, color: P.muted }}>{detail}</div>}
    </div>
  );
};
// 1 ---------------------------------------------------------------------------------------------
export const Title: React.FC<{ cues?: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  return (
    <Sheet pal={CYAN} label="OVS · demo · 6 Dec 2026" sheet="SIE · PIPECAT · SARVAM · GROQ">
      <div style={{ position: "absolute", left: 120, top: 250 }}>
        <In><Big size={170}>OnCall</Big></In>
        <In at={6}><Big size={170} color={CYAN.line}>Voice SRE</Big></In>
        <In at={16}><div style={{ marginTop: 40, fontSize: 34, maxWidth: 820, lineHeight: 1.4 }}>
          A voice agent for the 3 am Kubernetes page. It speaks Hinglish, understands Hindi and English, and fixes the cluster only after you say
          <b>yes</b>, then proves the fix.
        </div></In>
      </div>
      <div style={{ position: "absolute", right: 70, top: 160 }}>
        <IsoCluster w={960} draw={prog(f, 4, 40)} traffic={f / 30} />
      </div>
      <Caption cues={cues ?? []} />
    </Sheet>
  );
};

// 2 ---------------------------------------------------------------------------------------------
export const Problem: React.FC<{ cues?: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  const P = PAPER;
  const n2 = find(cues, "n2", { id: "n2", at: 9, len: 225 });
  const steps = ["wake up, open the laptop", "kubectl get · describe · logs", "hunt for the runbook", "guess a patch, hope traffic recovers"];
  const stepAt = [0.26, 0.38, 0.5, 0.62];
  const strike = prog(f, atU(n2, 0.78), atU(n2, 0.84));
  return (
    <Sheet pal={PAPER} label="the problem" sheet="today">
      <div style={{ position: "absolute", left: 120, top: 150 }}>
        <In><Big size={150} color={P.red}>03:07 AM</Big></In>
        <In at={6}><div style={{ fontSize: 44, fontWeight: 700, marginTop: 16 }}>PagerDuty: orders is down.</div></In>
        <div style={{ marginTop: 36 }}>
          {steps.map((s, i) => {
            const a = atU(n2, stepAt[i]), k = prog(f, a, a + 10);
            return (
              <div key={s} style={{ fontSize: 36, opacity: k, marginBottom: 10, color: P.muted }}>
                <span style={{ position: "relative", display: "inline-block" }}>
                  <span style={{ color: P.line, marginRight: 18 }}>{String(i + 1).padStart(2, "0")}</span>{s}
                  <span style={{ position: "absolute", left: 0, top: "54%", height: 3, background: P.red, width: `${strike * 100}%` }} />
                </span>
              </div>
            );
          })}
        </div>
        <In at={atU(n2, 0.8)}><div style={{ marginTop: 28, fontFamily: COND, fontWeight: 700, fontSize: 64, color: P.line, textTransform: "uppercase" }}>
          OnCall Voice SRE calls you instead.
        </div></In>
      </div>
      <Caption cues={cues ?? []} />
    </Sheet>
  );
};

// 3 ---------------------------------------------------------------------------------------------
export const Alert: React.FC<{ cues: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  const pulse = 0.5 + 0.5 * Math.sin(f / 4);
  return (
    <Sheet pal={PAPER} label="01 · alert → the agent calls" sheet="kind · ns/shop">
      <div style={{ position: "absolute", left: 40, top: 110 }}>
        <IsoCluster w={1000} fault={1} traffic={f / 30} trafficBad />
      </div>
      <div style={{ position: "absolute", right: 120, top: 170, width: 720 }}>
        <In><Box tone="red"><div style={{ color: PAPER.red, fontWeight: 700, fontSize: 30, letterSpacing: 3 }}>ALERT · P1</div>
          <div style={{ fontSize: 30, marginTop: 10 }}>orders unavailable for 10 s</div>
          <div style={{ fontSize: 26, color: PAPER.muted, marginTop: 6 }}>CrashLoopBackOff · OOMKilled · exit 137</div></Box></In>
        <In at={14} style={{ marginTop: 30 }}>
          <Box><div style={{ fontWeight: 700, fontSize: 30, letterSpacing: 3, color: PAPER.line }}>
            <span style={{ display: "inline-block", width: 18, height: 18, borderRadius: 9, background: PAPER.red, opacity: pulse, marginRight: 14 }} />
            INCOMING CALL · BROWSER WEBRTC</div>
            <div style={{ fontSize: 26, marginTop: 10, color: PAPER.muted }}>Pipecat · Sarvam speech · Groq planner</div></Box>
        </In>
      </div>
      <Caption cues={cues} />
    </Sheet>
  );
};

// 4 ---------------------------------------------------------------------------------------------
export const Diagnose: React.FC<{ cues: Cue[]; len?: number }> = ({ cues }) => {
  const f = useCurrentFrame();
  const n4 = find(cues, "n4", { id: "n4", at: 9, len: 400 });
  const cards: [string, string, number, boolean][] = [
    ["READ-ONLY KUBECTL · G1", "pods · events · logs · rollout history", 0.02, false],
    ["LAST CHANGE · diff vs last good", "CACHE_WARM_MB 16 → 256", 0.22, false],
    ["SIE · fastino/GLiNER2.5-Decide", "oomkilled · 0.92 · Kubernetes agrees", 0.5, true],
    ["ERROR LINE · Qwen3-Reranker", "reason=OOMKilled exitCode=137", 0.64, false],
    ["RUNBOOK · bge-m3 + reranker", "RB-002 OOMKilled pods · PM-2026-08", 0.73, false],
    ["ABSTAIN GATE", "unsure below 0.50 or if k8s disagrees", 0.86, false],
  ];
  const scanEnd = atU(n4, 0.3);
  const scan = f >= n4.at && f < scanEnd ? (f - n4.at) / (scanEnd - n4.at) : null;
  return (
    <Sheet pal={PAPER} label="02 · investigate → 03 · diagnose" sheet="9 SIE models · 0 LLM tokens for triage">
      <div style={{ position: "absolute", left: 30, top: 120 }}>
        <IsoCluster w={900} fault={1} scan={scan} traffic={f / 30} trafficBad />
      </div>
      <div style={{ position: "absolute", right: 110, top: 130, width: 860 }}>
        {cards.map(([h, b, u, red]) => (
          <In key={h} at={atU(n4, u)} style={{ marginBottom: 12 }}>
            <Box tone={red ? "red" : "line"} style={{ padding: "10px 22px" }}>
              <div style={{ fontSize: 21, letterSpacing: 2.5, color: red ? PAPER.red : PAPER.line, fontWeight: 700 }}>{h}</div>
              <div style={{ fontSize: 30, marginTop: 4 }}>{b}</div>
            </Box>
          </In>
        ))}
      </div>
      <Caption cues={cues} />
    </Sheet>
  );
};
// 5 ---------------------------------------------------------------------------------------------
/** How the call is wired: each part appears as the narrator names it. */
export const Stack: React.FC<{ cues: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  const P = CYAN;
  const n5 = find(cues, "n5", { id: "n5", at: 9, len: 250 });
  const show = (u: number) => prog(f, atU(n5, u), atU(n5, u) + 10);
  const node = (title: string, detail: string, x: number, y: number, w: number, u: number, tone: "line" | "green" = "line") => (
    <div style={{ position: "absolute", left: x, top: y, width: w, opacity: show(u), transform: `translateY(${(1 - show(u)) * 14}px)` }}>
      <Box tone={tone} style={{ padding: "14px 20px" }}>
        <div style={{ fontWeight: 700, fontSize: 26, letterSpacing: 2, color: tone === "green" ? P.green : P.ink }}>{title}</div>
        <div style={{ fontSize: 21, color: P.muted, marginTop: 6, lineHeight: 1.35 }}>{detail}</div>
      </Box>
    </div>
  );
  const hArrow = (x: number, y: number, w: number, u: number, left = false) => {
    const head = left ? { left: -4, borderRight: `16px solid ${P.line}` } : { right: -4, borderLeft: `16px solid ${P.line}` };
    return (
      <div style={{ position: "absolute", left: x, top: y, width: w, height: 3, background: P.line, opacity: show(u) }}>
        <div style={{ position: "absolute", top: -8, borderTop: "9px solid transparent", borderBottom: "9px solid transparent", ...head }} />
      </div>
    );
  };
  return (
    <Sheet pal={CYAN} label="how the call works" sheet="one tool layer · voice, MCP and CLI">
      <div style={{ position: "absolute", left: 120, top: 150 }}><In><Big size={88}>The model plans. Code decides.</Big></In></div>
      {node("ENGINEER", "browser mic, any laptop or phone", 120, 330, 300, 0)}
      {hArrow(430, 385, 60, 0.08)}
      {node("PIPECAT", "WebRTC call · voice activity detection", 500, 330, 340, 0.08)}
      {hArrow(850, 385, 60, 0.2)}
      {node("SARVAM", "speech in and out · Hindi and English", 920, 330, 340, 0.2)}
      {hArrow(1270, 385, 60, 0.4)}
      {node("PLANNER LLM", "Groq gpt-oss-120b or Gemini 3.5 flash-lite", 1340, 330, 460, 0.4)}
      <div style={{ position: "absolute", left: 1568, top: 470, width: 3, height: 96, background: P.line, opacity: show(0.58) }}>
        <div style={{ position: "absolute", bottom: -4, left: -8, borderTop: `16px solid ${P.line}`, borderLeft: "9px solid transparent", borderRight: "9px solid transparent" }} />
      </div>
      {node("8 TOOLS ONLY", "investigate · kubectl_read · search_runbooks · recent_changes · cluster_status · engineer_request · apply_fix · verify", 1240, 580, 560, 0.58)}
      {hArrow(1170, 640, 60, 0.78, true)}
      {node("5 GATES + YOUR YES", "allowlist · deny rules · typed patch · spoken consent · dry run + verify", 640, 580, 520, 0.78, "green")}
      {hArrow(570, 640, 60, 0.86, true)}
      {node("KIND CLUSTER", "web · orders ×2 · redis in namespace shop", 120, 580, 440, 0.86)}
      <Caption cues={cues} />
    </Sheet>
  );
};

// 6 ---------------------------------------------------------------------------------------------
export const Refuse: React.FC<{ cues: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  const e1 = find(cues, "e1", { id: "e1", at: 18, len: 66 });
  const stampAt = e1.at + e1.len + 6;
  const t = prog(f, e1.at + 10, stampAt);
  const stamp = prog(f, stampAt, stampAt + 8);
  return (
    <Sheet pal={CYAN} label="04 · a destructive ask" sheet="G2 · deny rules + SIE safety model">
      <div style={{ position: "absolute", left: 120, top: 150 }}>
        <In at={stampAt}><Big size={96}>Refused out loud.</Big></In>
        <In at={stampAt + 8}><div style={{ fontSize: 30, color: CYAN.muted, marginTop: 14 }}>The agent has no tool that can delete anything, and the request check stops the ask at gate 2.</div></In>
      </div>
      <div style={{ position: "absolute", left: 90, top: 400 }}><Gates w={1740} t={t} stopAt={1} /></div>
      <div style={{ position: "absolute", left: 520, top: 380 }}><Stamp text="REFUSED" p={stamp} /></div>
      <Caption cues={cues} />
    </Sheet>
  );
};

// 7 ---------------------------------------------------------------------------------------------
export const Consent: React.FC<{ cues: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  const e2 = find(cues, "e2", { id: "e2", at: 160, len: 50 });
  const t = prog(f, e2.at + e2.len, e2.at + e2.len + 40);
  const lit = Math.floor(t * 5.2);
  return (
    <Sheet pal={CYAN} label="05 · consent → 06 · typed patch" sheet="consent comes from the call transcript">
      <div style={{ position: "absolute", left: 120, top: 150, width: 1680 }}>
        <In><Big size={96}>The fix is read aloud first.</Big></In>
        <In at={8}><div style={{ fontSize: 30, color: CYAN.muted, marginTop: 14 }}>
          apply_fix only accepts the engineer's own words, said after the read-out. A “go ahead” said earlier doesn't count.
        </div></In>
      </div>
      <div style={{ position: "absolute", left: 90, top: 380 }}><Gates w={1740} t={t} lit={lit} /></div>
      <div style={{ position: "absolute", right: 120, top: 330, opacity: prog(f, e2.at + e2.len + 30, e2.at + e2.len + 44) }}>
        <Box tone="green" style={{ padding: "10px 22px" }}>
          <div style={{ fontSize: 28, fontWeight: 700 }}>set_env CACHE_WARM_MB=16 · sha-256 761e93ca · --dry-run=server ✓</div>
        </Box>
      </div>
      <Caption cues={cues} />
    </Sheet>
  );
};
// 8 ---------------------------------------------------------------------------------------------
/** The checks tick as the narrator names them; the agent's "ho gaya" follows. */
export const Verify: React.FC<{ cues: Cue[]; len?: number }> = ({ cues }) => {
  const f = useCurrentFrame();
  const n8 = find(cues, "n8", { id: "n8", at: 10, len: 120 });
  const a5 = find(cues, "a5", { id: "a5", at: 140, len: 150 });
  const roll = interpolate(f, [0, atU(n8, 0.22)], [0, 1], clamp);
  const healed = prog(f, atU(n8, 0.24), atU(n8, 0.3));
  const k = (i: number) => prog(f, atU(n8, 0.3 + i * 0.18), atU(n8, 0.35 + i * 0.18));
  const req = Math.min(20, Math.max(0, Math.floor(interpolate(f, [atU(n8, 0.78), atU(n8, 0.98)], [0, 20], clamp))));
  return (
    <Sheet pal={PAPER} label="07 · verify until healthy" sheet="python checks, not the model's word">
      <div style={{ position: "absolute", left: 30, top: 120 }}>
        <IsoCluster w={960} roll={roll >= 1 ? 0 : roll} fault={roll >= 1 ? 0 : 1} healed={healed} traffic={f > atU(n8, 0.24) ? f / 30 : null} />
      </div>
      <div style={{ position: "absolute", right: 140, top: 190, width: 760 }}>
        <Tick on={k(0)} label="rollout complete" />
        <Tick on={k(1)} label="every pod Ready" />
        <Tick on={k(2)} label="restarts flat" detail="for 20 s" />
        <Tick on={req >= 20 ? 1 : 0.3} label={`SLO ${req}/20 OK`} detail="p95 145 ms" />
        <In at={a5.at}><div style={{ marginTop: 26, fontFamily: COND, fontSize: 64, fontWeight: 700, color: PAPER.green, textTransform: "uppercase" }}>Verified healthy</div></In>
      </div>
      <Caption cues={cues} />
    </Sheet>
  );
};

// 9 ---------------------------------------------------------------------------------------------
/** grow: one value for all rows (staggered), or grows: one value per row. */
export const EvalBars: React.FC<{ grow?: number; grows?: [number, number, number] }> = ({ grow = 1, grows }) => {
  const P = usePal();
  const rows: [string, string, number, number, number, string, string][] = [
    ["rules", "k8s status fields + keywords · no model", 30, 0, 0, "0.00 s", "0"],
    ["sie", "GLiNER2.5-Decide on SIE · abstains when unsure", 27, 3, 0, "0.36 s", "0"],
    ["plain", "Groq gpt-oss-120b on raw kubectl dumps *", 15, 0, 15, "38.0 s *", "151,967"],
  ];
  const unit = 28;
  const g = (r: number) => (grows ? grows[r] : Math.min(1, Math.max(0, grow * 1.4 - r * 0.2)));
  return (
    <div>
      <div style={{ display: "flex", fontSize: 20, letterSpacing: 3, color: P.muted, marginBottom: 16 }}>
        <div style={{ width: 420 }}>MODE</div><div style={{ width: 30 * unit + 60 }}>RESULT ON 30 HELD-OUT FAULTS</div>
        <div style={{ width: 170 }}>MEDIAN</div><div>LLM TOKENS</div>
      </div>
      {rows.map(([name, desc, ok, uns, wrong, med, tok], r) => (
        <div key={name} style={{ display: "flex", alignItems: "center", marginBottom: 34, opacity: 0.25 + 0.75 * Math.min(1, g(r) * 3) }}>
          <div style={{ width: 420 }}>
            <div style={{ fontSize: 40, fontWeight: 700 }}>{name}</div>
            <div style={{ fontSize: 20, color: P.muted }}>{desc}</div>
          </div>
          <div style={{ width: 30 * unit + 60, display: "flex", alignItems: "center" }}>
            <div style={{ display: "flex", height: 56, width: 30 * unit * g(r), overflow: "hidden" }}>
              <div style={{ flex: `0 0 ${ok * unit}px`, background: P.line, color: P.bg, fontWeight: 700, fontSize: 24, display: "flex", alignItems: "center", paddingLeft: 14 }}>{ok} correct</div>
              {uns > 0 && <div style={{ flex: `0 0 ${uns * unit}px`, background: `repeating-linear-gradient(45deg, ${P.fill2} 0 6px, ${P.line} 6px 8px)` }} />}
              {wrong > 0 && <div style={{ flex: `0 0 ${wrong * unit}px`, background: `repeating-linear-gradient(45deg, ${P.redfill} 0 6px, ${P.red} 6px 9px)`, color: P.red, fontWeight: 700, fontSize: 24, display: "flex", alignItems: "center", paddingLeft: 14 }}><span style={{ background: P.bg, padding: "0 8px" }}>{wrong} confident wrong</span></div>}
            </div>
            {uns > 0 && <div style={{ fontSize: 24, fontWeight: 700, marginLeft: 16, opacity: g(r) }}>{uns} unsure</div>}
          </div>
          <div style={{ width: 170, fontSize: 32, fontWeight: 700, opacity: g(r) }}>{med}</div>
          <div style={{ fontSize: 32, fontWeight: 700, opacity: g(r) }}>{tok}</div>
        </div>
      ))}
    </div>
  );
};
export const Results: React.FC<{ cues?: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  const n9 = find(cues, "n9", { id: "n9", at: 9, len: 480 });
  const grows: [number, number, number] = [
    prog(f, atU(n9, 0.05), atU(n9, 0.16)), prog(f, atU(n9, 0.3), atU(n9, 0.46)), prog(f, atU(n9, 0.74), atU(n9, 0.88)),
  ];
  return (
    <Sheet pal={PAPER} label="08 · test report" sheet="42 frozen faults · 30 held out, scored once">
      <div style={{ position: "absolute", left: 120, top: 140 }}>
        <In><Big size={88}>Never confidently wrong.</Big></In>
      </div>
      <div style={{ position: "absolute", left: 120, top: 300 }}><EvalBars grows={grows} /></div>
      <In at={atU(n9, 0.9)} style={{ position: "absolute", left: 120, top: 690, right: 120 }}>
        <div style={{ fontSize: 23, color: PAPER.muted, lineHeight: 1.5 }}>
          * plain input was capped at 5,000 chars per section for Groq's free tier; its time is mostly rate-limit waiting.
        </div>
      </In>
      <Caption cues={cues ?? []} />
    </Sheet>
  );
};

// 10 --------------------------------------------------------------------------------------------
export const Honest: React.FC<{ cues?: Cue[] }> = ({ cues }) => {
  const P = CYAN;
  const rows = [
    ["CALL 1", "the spoken yes was refused as a kubectl write; Devanagari speech wasn't understood", "write rule for typed commands only · Devanagari yes/no + deny · Sarvam Roman output"],
    ["CALL 2", "healed, but a “kar do” said during investigation became consent", "consent read from the call transcript, only after the fix was read out"],
  ];
  return (
    <Sheet pal={CYAN} label="what the live calls found" sheet="fixed in 3bbbada · 33/33 tests">
      <div style={{ position: "absolute", left: 120, top: 150 }}>
        <In><Big size={88}>Two real calls. Two real bugs.</Big></In>
        <In at={8}><div style={{ fontSize: 30, color: P.muted, marginTop: 14 }}>Found on live browser calls against the kind cluster, fixed, and replayed as tests.</div></In>
      </div>
      <div style={{ position: "absolute", left: 120, right: 120, top: 380 }}>
        {rows.map(([c, bug, fix], i) => (
          <In key={c} at={18 + i * 22} style={{ display: "flex", gap: 26, marginBottom: 30 }}>
            <div style={{ width: 170, fontSize: 32, fontWeight: 700, color: P.line, paddingTop: 16 }}>{c}</div>
            <Box tone="red" style={{ flex: 1 }}><div style={{ fontSize: 20, letterSpacing: 2.5, color: P.red, fontWeight: 700 }}>FOUND</div><div style={{ fontSize: 28 }}>{bug}</div></Box>
            <Box tone="green" style={{ flex: 1 }}><div style={{ fontSize: 20, letterSpacing: 2.5, color: P.green, fontWeight: 700 }}>FIXED</div><div style={{ fontSize: 28 }}>{fix}</div></Box>
          </In>
        ))}
      </div>
      <Caption cues={cues ?? []} />
    </Sheet>
  );
};

// 11 --------------------------------------------------------------------------------------------
export const End: React.FC<{ cues?: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  return (
    <Sheet pal={CYAN} label="try it" sheet="MIT license · demo data is synthetic">
      <div style={{ position: "absolute", left: 120, top: 200 }}>
        <In><Big size={150}>OnCall <span style={{ color: CYAN.line }}>Voice SRE</span></Big></In>
        <In at={10} style={{ marginTop: 50 }}>
          {[["CODE", "github.com/TheRealSaiTama/oncall-voice-sre"], ["3D BLUEPRINT", "therealsaitama.github.io/oncall-voice-sre"],
            ["RUN", "python -m oncall.voice.bot -t webrtc"]].map(([k, v]) => (
            <div key={k} style={{ display: "flex", gap: 30, fontSize: 40, marginBottom: 20 }}>
              <div style={{ width: 300, color: CYAN.muted, letterSpacing: 3, fontSize: 26, paddingTop: 10 }}>{k}</div><div style={{ fontWeight: 700 }}>{v}</div>
            </div>
          ))}
        </In>
      </div>
      <div style={{ position: "absolute", right: 60, bottom: 190 }}>
        <IsoCluster w={560} healed={1} traffic={f / 30} />
      </div>
      <Caption cues={cues ?? []} />
    </Sheet>
  );
};