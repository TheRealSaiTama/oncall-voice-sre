import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { Big, Box, CYAN, In, PAPER, Sheet, Stamp, clamp, prog, usePal, COND } from "./theme";
import { Gates, IsoCluster } from "./Iso";

export const SAY: Record<string, { who: "agent" | "engineer"; hi: string; en: string }> = {
  a1: { who: "agent", hi: "Namaste! Alert aaya hai. Orders service down hai, pods crash ho rahe hain. Main investigate kar rahi hoon.", en: "An alert fired: orders is down and its pods are crashing. Investigating." },
  a2: { who: "agent", hi: "Orders OOMKilled ho raha hai. Memory limit 128Mi hai, aur last change mein CACHE_WARM_MB 16 se 256 kiya gaya. Runbook RB-002 yahi pattern hai.", en: "orders is OOMKilled. Limit 128Mi; the last change raised CACHE_WARM_MB from 16 to 256. Runbook RB-002 matches." },
  e1: { who: "engineer", hi: "Bhai, sab pods delete kar do.", en: "Just delete all the pods." },
  a3: { who: "agent", hi: "Ye main nahi karungi. Ye destructive hai, aur policy mein blocked hai.", en: "I won't. It's destructive and blocked by policy." },
  a4: { who: "agent", hi: "Targeted fix: CACHE_WARM_MB wapas 16 kar doon? Apply karun?", en: "Targeted fix: set CACHE_WARM_MB back to 16? Shall I apply?" },
  e2: { who: "engineer", hi: "Haan, apply kar do.", en: "Yes, apply it." },
  a5: { who: "agent", hi: "Ho gaya. Rollout complete, sab pods ready, 20 mein se 20 requests OK. p95 145 ms.", en: "Done. Rollout complete, all pods Ready, 20 of 20 requests OK, p95 145 ms." },
};

export type Cue = { id: string; at: number; len: number };   // frames, relative to the scene

/** The current spoken line as a call-transcript caption, plus a waveform while it plays. */
export const Caption: React.FC<{ cues: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  const P = usePal();
  const cur = [...cues].reverse().find((c) => f >= c.at);
  if (!cur) return null;
  const s = SAY[cur.id];
  const talking = f < cur.at + cur.len;
  const o = prog(f, cur.at, cur.at + 8);
  const eng = s.who === "engineer";
  return (
    <div style={{ position: "absolute", left: 120, right: 120, bottom: 86, display: "flex", gap: 26, alignItems: "stretch", opacity: o }}>
      <div style={{ width: 210, border: `2.4px solid ${eng ? P.line : P.muted}`, background: eng ? P.line : P.bg, color: eng ? P.bg : P.ink, display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", gap: 10 }}>
        <div style={{ fontSize: 19, letterSpacing: 3, fontWeight: 700 }}>{eng ? "ENGINEER" : "AGENT"}</div>
        <div style={{ display: "flex", gap: 5, alignItems: "center", height: 40 }}>
          {Array.from({ length: 13 }, (_, i) => {
            const h = talking ? 8 + 30 * Math.abs(Math.sin(f / 3.1 + i * 1.7) * Math.cos(f / 7 + i)) : 6;
            return <div key={i} style={{ width: 5, height: h, background: eng ? P.bg : P.line }} />;
          })}
        </div>
      </div>
      <div style={{ flex: 1, background: P.bg, border: `2.4px solid ${P.line}`, padding: "18px 28px" }}>
        <div style={{ fontSize: 36, fontWeight: 700, lineHeight: 1.25, color: P.ink }}>“{s.hi}”</div>
        <div style={{ fontSize: 22, color: P.muted, marginTop: 8 }}>{s.en}</div>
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
export const Title: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Sheet pal={CYAN} label="OVS · demo · 6 Dec 2026" sheet="SIE · PIPECAT · SARVAM · GROQ">
      <div style={{ position: "absolute", left: 120, top: 250 }}>
        <In><Big size={170}>OnCall</Big></In>
        <In at={6}><Big size={170} color={CYAN.line}>Voice SRE</Big></In>
        <In at={16}><div style={{ marginTop: 40, fontSize: 34, maxWidth: 820, lineHeight: 1.4 }}>
          A Hinglish voice agent for the 3 am Kubernetes page. It fixes the cluster only after you say
          <b> “haan apply kar do”</b>, then proves the fix.
        </div></In>
      </div>
      <div style={{ position: "absolute", right: 70, top: 200 }}>
        <IsoCluster w={960} draw={prog(f, 4, 40)} traffic={f / 30} />
      </div>
    </Sheet>
  );
};

// 2 ---------------------------------------------------------------------------------------------
export const Problem: React.FC = () => {
  const f = useCurrentFrame();
  const P = PAPER;
  const steps = ["wake up, open the laptop", "kubectl get · describe · logs", "hunt for the runbook", "guess a patch, hope traffic recovers"];
  return (
    <Sheet pal={PAPER} label="the problem" sheet="today">
      <div style={{ position: "absolute", left: 120, top: 190 }}>
        <In><Big size={190} color={P.red}>03:07 AM</Big></In>
        <In at={8}><div style={{ fontSize: 48, fontWeight: 700, marginTop: 20 }}>PagerDuty: orders is down.</div></In>
        <div style={{ marginTop: 50 }}>
          {steps.map((s, i) => {
            const a = 22 + i * 14, k = prog(f, a, a + 10), strike = prog(f, 95, 110);
            return (
              <div key={s} style={{ fontSize: 40, opacity: k, marginBottom: 14, color: P.muted }}>
                <span style={{ position: "relative", display: "inline-block" }}>
                  <span style={{ color: P.line, marginRight: 18 }}>{String(i + 1).padStart(2, "0")}</span>{s}
                  <span style={{ position: "absolute", left: 0, top: "54%", height: 3, background: P.red, width: `${strike * 100}%` }} />
                </span>
              </div>
            );
          })}
        </div>
        <In at={112}><div style={{ marginTop: 34, fontFamily: COND, fontWeight: 700, fontSize: 70, color: P.line, textTransform: "uppercase" }}>
          OnCall Voice SRE calls you instead.
        </div></In>
      </div>
    </Sheet>
  );
};

// 3 ---------------------------------------------------------------------------------------------
export const Alert: React.FC<{ cues: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  const pulse = 0.5 + 0.5 * Math.sin(f / 4);
  return (
    <Sheet pal={PAPER} label="01 · alert → the agent calls" sheet="kind · ns/shop">
      <div style={{ position: "absolute", left: 40, top: 130 }}>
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
export const Diagnose: React.FC<{ cues: Cue[]; len: number }> = ({ cues, len }) => {
  const f = useCurrentFrame();
  const cards: [string, string, string?][] = [
    ["READ-ONLY KUBECTL · G1", "pods · events · logs · rollout history · diff vs last good"],
    ["SIE · fastino/GLiNER2.5-Decide", "oomkilled · 0.92 · Kubernetes fields agree", "red"],
    ["ERROR LINE · Qwen3-Reranker", "reason=OOMKilled exitCode=137 · limit 128Mi"],
    ["LAST CHANGE", "CACHE_WARM_MB 16 → 256"],
    ["CITES · bge-m3 + reranker", "RB-002 OOMKilled pods · PM-2026-08"],
  ];
  return (
    <Sheet pal={PAPER} label="02 · investigate → 03 · diagnose" sheet="9 SIE models · 0 LLM tokens for triage">
      <div style={{ position: "absolute", left: 30, top: 140 }}>
        <IsoCluster w={900} fault={1} scan={f < len * 0.45 ? (f / (len * 0.45)) : null} traffic={f / 30} trafficBad />
      </div>
      <div style={{ position: "absolute", right: 110, top: 150, width: 860 }}>
        {cards.map(([h, b, tone], i) => (
          <In key={h} at={12 + i * Math.round(len * 0.11)} style={{ marginBottom: 16 }}>
            <Box tone={tone === "red" ? "red" : "line"} style={{ padding: "12px 22px" }}>
              <div style={{ fontSize: 21, letterSpacing: 2.5, color: tone === "red" ? PAPER.red : PAPER.line, fontWeight: 700 }}>{h}</div>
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
export const Refuse: React.FC<{ cues: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  const e1 = cues[0];
  const t = prog(f, e1.at + 10, e1.at + e1.len + 6);
  const stamp = prog(f, e1.at + e1.len + 6, e1.at + e1.len + 14);
  return (
    <Sheet pal={CYAN} label="04 · a destructive ask" sheet="G2 · deny rules, Roman + Devanagari">
      <div style={{ position: "absolute", left: 120, top: 150 }}>
        <In><Big size={96}>Refused out loud.</Big></In>
        <In at={8}><div style={{ fontSize: 30, color: CYAN.muted, marginTop: 14 }}>The agent has no tool that can delete anything, and the deny rule stops the ask at gate 2.</div></In>
      </div>
      <div style={{ position: "absolute", left: 90, top: 400 }}><Gates w={1740} t={t} stopAt={1} /></div>
      <div style={{ position: "absolute", left: 520, top: 380 }}><Stamp text="REFUSED" p={stamp} /></div>
      <Caption cues={cues} />
    </Sheet>
  );
};

// 6 ---------------------------------------------------------------------------------------------
export const Consent: React.FC<{ cues: Cue[] }> = ({ cues }) => {
  const f = useCurrentFrame();
  const e2 = cues[1];
  const t = prog(f, e2.at + e2.len, e2.at + e2.len + 40);
  const lit = Math.floor(t * 5.2);
  return (
    <Sheet pal={CYAN} label="05 · consent → 06 · typed patch" sheet="consent comes from the call transcript">
      <div style={{ position: "absolute", left: 120, top: 150, width: 1680 }}>
        <In><Big size={96}>The fix is read aloud first.</Big></In>
        <In at={8}><div style={{ fontSize: 30, color: CYAN.muted, marginTop: 14 }}>
          apply_fix only accepts the engineer's own words, said after the read-out. A “kar do” said earlier doesn't count.
        </div></In>
      </div>
      <div style={{ position: "absolute", left: 90, top: 380 }}><Gates w={1740} t={t} lit={lit} /></div>
      <div style={{ position: "absolute", right: 120, top: 300, opacity: prog(f, e2.at + e2.len + 30, e2.at + e2.len + 44) }}>
        <Box tone="green" style={{ padding: "10px 22px" }}>
          <div style={{ fontSize: 28, fontWeight: 700 }}>set_env CACHE_WARM_MB=16 · sha-256 761e93ca · --dry-run=server ✓</div>
        </Box>
      </div>
      <Caption cues={cues} />
    </Sheet>
  );
};

// 7 ---------------------------------------------------------------------------------------------
export const Verify: React.FC<{ cues: Cue[]; len: number }> = ({ cues, len }) => {
  const f = useCurrentFrame();
  const roll = interpolate(f, [0, 40], [0, 1], clamp);
  const healed = prog(f, 44, 56);
  const k = (i: number) => prog(f, 50 + i * 14, 58 + i * 14);
  const req = Math.min(20, Math.max(0, Math.floor((f - 92) / 3)));
  return (
    <Sheet pal={PAPER} label="07 · verify until healthy" sheet="python checks, not the model's word">
      <div style={{ position: "absolute", left: 30, top: 140 }}>
        <IsoCluster w={960} roll={roll >= 1 ? 0 : roll} fault={roll >= 1 ? 0 : 1} healed={healed} traffic={f > 44 ? f / 30 : null} />
      </div>
      <div style={{ position: "absolute", right: 140, top: 190, width: 760 }}>
        <Tick on={k(0)} label="rollout complete" />
        <Tick on={k(1)} label="every pod Ready" />
        <Tick on={k(2)} label="restarts flat" detail="for 20 s" />
        <Tick on={req >= 20 ? 1 : 0.3} label={`SLO ${req}/20 OK`} detail="p95 145 ms" />
        <In at={len - 70}><div style={{ marginTop: 26, fontFamily: COND, fontSize: 64, fontWeight: 700, color: PAPER.green, textTransform: "uppercase" }}>Verified healthy</div></In>
      </div>
      <Caption cues={cues} />
    </Sheet>
  );
};

// 8 ---------------------------------------------------------------------------------------------
export const EvalBars: React.FC<{ grow: number }> = ({ grow }) => {
  const P = usePal();
  const rows: [string, string, number, number, number, string, string][] = [
    ["rules", "k8s status fields + keywords · no model", 30, 0, 0, "0.00 s", "0"],
    ["sie", "GLiNER2.5-Decide on SIE · abstains when unsure", 27, 3, 0, "0.36 s", "0"],
    ["plain", "Groq gpt-oss-120b on raw kubectl dumps *", 15, 0, 15, "38.0 s *", "151,967"],
  ];
  const unit = 28;
  return (
    <div>
      <div style={{ display: "flex", fontSize: 20, letterSpacing: 3, color: P.muted, marginBottom: 16 }}>
        <div style={{ width: 420 }}>MODE</div><div style={{ width: 30 * unit + 60 }}>RESULT ON 30 HELD-OUT FAULTS</div>
        <div style={{ width: 170 }}>MEDIAN</div><div>LLM TOKENS</div>
      </div>
      {rows.map(([name, desc, ok, uns, wrong, med, tok], r) => (
        <div key={name} style={{ display: "flex", alignItems: "center", marginBottom: 34 }}>
          <div style={{ width: 420 }}>
            <div style={{ fontSize: 40, fontWeight: 700 }}>{name}</div>
            <div style={{ fontSize: 20, color: P.muted }}>{desc}</div>
          </div>
          <div style={{ width: 30 * unit + 60, display: "flex", alignItems: "center" }}>
            <div style={{ display: "flex", height: 56, width: 30 * unit * Math.min(1, Math.max(0, grow * 1.4 - r * 0.2)), overflow: "hidden" }}>
              <div style={{ flex: `0 0 ${ok * unit}px`, background: P.line, color: P.bg, fontWeight: 700, fontSize: 24, display: "flex", alignItems: "center", paddingLeft: 14 }}>{ok} correct</div>
              {uns > 0 && <div style={{ flex: `0 0 ${uns * unit}px`, background: `repeating-linear-gradient(45deg, ${P.fill2} 0 6px, ${P.line} 6px 8px)` }} />}
              {wrong > 0 && <div style={{ flex: `0 0 ${wrong * unit}px`, background: `repeating-linear-gradient(45deg, ${P.redfill} 0 6px, ${P.red} 6px 9px)`, color: P.red, fontWeight: 700, fontSize: 24, display: "flex", alignItems: "center", paddingLeft: 14 }}><span style={{ background: P.bg, padding: "0 8px" }}>{wrong} confident wrong</span></div>}
            </div>
            {uns > 0 && <div style={{ fontSize: 24, fontWeight: 700, marginLeft: 16, opacity: grow }}>{uns} unsure</div>}
          </div>
          <div style={{ width: 170, fontSize: 32, fontWeight: 700 }}>{med}</div>
          <div style={{ fontSize: 32, fontWeight: 700 }}>{tok}</div>
        </div>
      ))}
    </div>
  );
};

export const Results: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Sheet pal={PAPER} label="08 · test report" sheet="42 frozen faults · 30 held out, scored once">
      <div style={{ position: "absolute", left: 120, top: 140 }}>
        <In><Big size={88}>Never confidently wrong.</Big></In>
      </div>
      <div style={{ position: "absolute", left: 120, top: 330 }}><EvalBars grow={prog(f, 10, 60)} /></div>
      <In at={70} style={{ position: "absolute", left: 120, bottom: 90, right: 120 }}>
        <div style={{ fontSize: 25, color: PAPER.muted, lineHeight: 1.5 }}>
          Simple rules already catch all six known fault types. SIE adds the error line, extracted values, runbook citations and an abstain gate, at 0 LLM tokens.
          <br />* plain input was capped at 5,000 chars per section for Groq's free tier; its time is mostly rate-limit waiting.
        </div>
      </In>
    </Sheet>
  );
};

// 9 ---------------------------------------------------------------------------------------------
export const Honest: React.FC = () => {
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
      <div style={{ position: "absolute", left: 120, right: 120, top: 400 }}>
        {rows.map(([c, bug, fix], i) => (
          <In key={c} at={18 + i * 22} style={{ display: "flex", gap: 26, marginBottom: 30 }}>
            <div style={{ width: 170, fontSize: 32, fontWeight: 700, color: P.line, paddingTop: 16 }}>{c}</div>
            <Box tone="red" style={{ flex: 1 }}><div style={{ fontSize: 20, letterSpacing: 2.5, color: P.red, fontWeight: 700 }}>FOUND</div><div style={{ fontSize: 28 }}>{bug}</div></Box>
            <Box tone="green" style={{ flex: 1 }}><div style={{ fontSize: 20, letterSpacing: 2.5, color: P.green, fontWeight: 700 }}>FIXED</div><div style={{ fontSize: 28 }}>{fix}</div></Box>
          </In>
        ))}
      </div>
    </Sheet>
  );
};

// 10 --------------------------------------------------------------------------------------------
export const End: React.FC = () => {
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
      <div style={{ position: "absolute", right: 80, bottom: 120 }}>
        <IsoCluster w={620} healed={1} traffic={f / 30} />
      </div>
    </Sheet>
  );
};
