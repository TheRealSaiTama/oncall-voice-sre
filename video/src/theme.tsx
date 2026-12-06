import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { loadFont as loadMono } from "@remotion/google-fonts/IBMPlexMono";
import { loadFont as loadCond } from "@remotion/google-fonts/IBMPlexSansCondensed";

export const MONO = loadMono("normal", { weights: ["400", "500", "700"], subsets: ["latin"] }).fontFamily;
export const COND = loadCond("normal", { weights: ["500", "700"], subsets: ["latin"] }).fontFamily;

export type Pal = typeof PAPER;
export const PAPER = {
  bg: "#f2efe6", minor: "#e5e0d2", major: "#d6cfbb", line: "#1d4f91", ink: "#13233d", muted: "#5d6b80",
  red: "#b8322a", redfill: "#f4d6cf", green: "#2c7a4b", fill: "#f8f6f0", fill2: "#ebe7db", fill3: "#ded8c7",
};
export const CYAN: Pal = {
  bg: "#0f3866", minor: "#164479", major: "#1f538f", line: "#e6f0ff", ink: "#f5f9ff", muted: "#a9c3e8",
  red: "#ff9d8f", redfill: "#5b2b45", green: "#97e8b8", fill: "#123f72", fill2: "#184b85", fill3: "#1d5596",
};
export const PalCtx = React.createContext<Pal>(PAPER);
export const usePal = () => React.useContext(PalCtx);

export const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const ease = (x: number) => (x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2);
/** 0..1 progress of a window [a, b] in frames, eased */
export const prog = (f: number, a: number, b: number) => ease(interpolate(f, [a, b], [0, 1], clamp));

export const Sheet: React.FC<{ pal?: Pal; label: string; sheet?: string; children: React.ReactNode }> = ({
  pal = PAPER, label, sheet, children,
}) => {
  const f = useCurrentFrame();
  const o = prog(f, 0, 12);
  return (
    <PalCtx.Provider value={pal}>
      <AbsoluteFill style={{ background: pal.bg, fontFamily: MONO, color: pal.ink }}>
        <AbsoluteFill style={{
          margin: 22, border: `2.6px solid ${pal.line}`,
          backgroundImage: `linear-gradient(${pal.major} 1.2px, transparent 1.2px), linear-gradient(90deg, ${pal.major} 1.2px, transparent 1.2px), linear-gradient(${pal.minor} 1px, transparent 1px), linear-gradient(90deg, ${pal.minor} 1px, transparent 1px)`,
          backgroundSize: "90px 90px, 90px 90px, 18px 18px, 18px 18px", opacity: 0.35 + 0.65 * o,
        }} />
        <AbsoluteFill style={{ margin: 32, border: `1px solid ${pal.line}` }} />
        <div style={{ position: "absolute", left: 66, top: 56, fontSize: 19, letterSpacing: 4, color: pal.muted, textTransform: "uppercase" }}>
          {label}
        </div>
        {sheet && (
          <div style={{ position: "absolute", right: 66, top: 56, fontSize: 19, letterSpacing: 4, color: pal.muted }}>{sheet}</div>
        )}
        {children}
      </AbsoluteFill>
    </PalCtx.Provider>
  );
};

/** Fades and lifts children in over `dur` frames starting at `at`. */
export const In: React.FC<{ at?: number; dur?: number; dy?: number; style?: React.CSSProperties; children: React.ReactNode }> = ({
  at = 0, dur = 14, dy = 14, style, children,
}) => {
  const f = useCurrentFrame();
  const p = prog(f, at, at + dur);
  return <div style={{ opacity: p, transform: `translateY(${(1 - p) * dy}px)`, ...style }}>{children}</div>;
};

export const Box: React.FC<{ tone?: "line" | "red" | "green"; style?: React.CSSProperties; children: React.ReactNode }> = ({
  tone = "line", style, children,
}) => {
  const p = usePal();
  return (
    <div style={{ background: p.bg, border: `2.4px solid ${p[tone]}`, borderLeftWidth: 10, padding: "18px 24px", ...style }}>
      {children}
    </div>
  );
};

export const Big: React.FC<{ children: React.ReactNode; size?: number; color?: string; style?: React.CSSProperties }> = ({
  children, size = 120, color, style,
}) => {
  const p = usePal();
  return (
    <div style={{ fontFamily: COND, fontWeight: 700, fontSize: size, lineHeight: 0.95, letterSpacing: 2, textTransform: "uppercase", color: color ?? p.ink, ...style }}>
      {children}
    </div>
  );
};

export const Stamp: React.FC<{ text: string; p: number; tone?: "red" | "green" }> = ({ text, p: k, tone = "red" }) => {
  const pal = usePal();
  return (
    <div style={{
      display: "inline-block", fontWeight: 700, fontSize: 46, letterSpacing: 8, color: pal[tone], background: pal.bg,
      border: `5px solid ${pal[tone]}`, padding: "8px 26px", opacity: k,
      transform: `rotate(-7deg) scale(${1.6 - 0.6 * k})`,
    }}>{text}</div>
  );
};
