import React from "react";
import { usePal } from "./theme";

/** Isometric blueprint of the kind cluster: node, ns/shop, web, orders x2, redis.
 *  fault 0..1 turns orders red; roll 0..1 sinks and raises the orders pods; healed shows ticks;
 *  traffic is a phase in seconds (or null) for the request dots; scan 0..1 sweeps a plane across. */
export const IsoCluster: React.FC<{
  w?: number; fault?: number; roll?: number; healed?: number; traffic?: number | null; trafficBad?: boolean; scan?: number | null; draw?: number;
}> = ({ w = 900, fault = 0, roll = 0, healed = 0, traffic = null, trafficBad = false, scan = null, draw = 1 }) => {
  const P = usePal();
  const s = w / 15.5, cx = w * 0.5, cy = w * 0.2;
  const p = (x: number, y: number, z: number): [number, number] => [cx + (x - y) * 0.866 * s, cy + (x + y) * 0.5 * s - z * s];
  const poly = (pts: [number, number][]) => pts.map(([a, b]) => `${a.toFixed(1)},${b.toFixed(1)}`).join(" ");
  const faces = (x: number, y: number, z: number, bw: number, d: number, h: number) => ({
    top: [p(x, y, z + h), p(x + bw, y, z + h), p(x + bw, y + d, z + h), p(x, y + d, z + h)] as [number, number][],
    left: [p(x, y + d, z), p(x + bw, y + d, z), p(x + bw, y + d, z + h), p(x, y + d, z + h)] as [number, number][],
    right: [p(x + bw, y, z), p(x + bw, y + d, z), p(x + bw, y + d, z + h), p(x + bw, y, z + h)] as [number, number][],
  });
  const block = (key: string, b: number[], red = 0, hScale = 1) => {
    const [x, y, z, bw, d, h] = b;
    const f = faces(x, y, z, bw, d, h * hScale);
    const stroke = red > 0.5 ? P.red : P.line;
    return (
      <g key={key} opacity={draw}>
        <polygon points={poly(f.left)} fill={red > 0.5 ? "url(#hr)" : "url(#h1)"} stroke={stroke} strokeWidth={2} strokeLinejoin="round" />
        <polygon points={poly(f.right)} fill={red > 0.5 ? "url(#hr)" : "url(#h2)"} stroke={stroke} strokeWidth={2} strokeLinejoin="round" />
        <polygon points={poly(f.top)} fill={red > 0.5 ? P.redfill : P.fill} stroke={stroke} strokeWidth={2} strokeLinejoin="round" />
      </g>
    );
  };
  const web = [1.5, 2.9, 0.85, 1.4, 1.4, 1.5], oA = [4.1, 1.9, 0.85, 1.4, 1.4, 1.9], oB = [4.1, 3.9, 0.85, 1.4, 1.4, 1.9],
    redis = [6.9, 2.9, 0.85, 1.4, 1.4, 1.2];
  const cen: Record<string, [number, number]> = { web: [2.2, 3.6], A: [4.8, 2.6], B: [4.8, 4.6], redis: [7.6, 3.6] };
  const routes = [["web", "A", "redis"], ["web", "B", "redis"]];
  const rollScale = roll <= 0 ? 1 : roll < 0.5 ? 1 - roll * 2 * 0.95 : 0.05 + (roll - 0.5) * 2 * 0.95;
  const redNow = roll > 0 ? (roll < 0.5 ? 1 : 0) : fault;
  const dots: React.ReactNode[] = [];
  if (traffic !== null) {
    routes.forEach((r, ri) => {
      for (let k = 0; k < 4; k++) {
        let u = ((traffic * 0.42 + k / 4 + ri * 0.12) % 1 + 1) % 1;
        if (trafficBad) u = u * 0.5;
        const seg = u < 0.5 ? 0 : 1, t = (u % 0.5) * 2;
        const a = cen[r[seg]], b = cen[r[seg + 1]];
        const [dx, dy] = p(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 1.1);
        dots.push(<circle key={`${ri}-${k}`} cx={dx} cy={dy} r={6} fill={trafficBad && u > 0.3 ? P.red : P.line} />);
      }
    });
  }
  const tick = (b: number[], key: string) => {
    const [tx, ty] = p(b[0] + 0.7, b[1] + 0.7, b[2] + b[5] + 0.6);
    return (
      <g key={key} opacity={healed} transform={`translate(${tx},${ty}) scale(${0.6 + 0.4 * healed})`}>
        <circle r={17} fill={P.bg} stroke={P.green} strokeWidth={3} />
        <path d="M-8 0 l6 6 l11 -12" fill="none" stroke={P.green} strokeWidth={3.5} />
      </g>
    );
  };
  return (
    <svg width={w} height={w * 0.68} viewBox={`0 0 ${w} ${w * 0.68}`} style={{ overflow: "visible" }}>
      <defs>
        <pattern id="h1" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="9" height="9" fill={P.fill2} /><path d="M0 0V9" stroke={P.line} strokeWidth="1.3" opacity=".45" />
        </pattern>
        <pattern id="h2" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="7" height="7" fill={P.fill3} /><path d="M0 0V7" stroke={P.line} strokeWidth="1.3" opacity=".55" />
        </pattern>
        <pattern id="hr" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">
          <rect width="8" height="8" fill={P.redfill} /><path d="M0 0V8" stroke={P.red} strokeWidth="1.8" />
        </pattern>
      </defs>
      {block("node", [0, 0, 0, 10, 7, 0.6])}
      {block("plate", [0.8, 0.8, 0.6, 8.4, 5.4, 0.25])}
      {routes.map((r, i) => (
        <polyline key={i} points={poly(r.map((k) => p(cen[k][0], cen[k][1], 1.1)))} fill="none" stroke={P.line} strokeWidth={1.6} strokeDasharray="7 6" />
      ))}
      {dots}
      {block("web", web)}
      {block("oA", oA, redNow, rollScale)}
      {block("oB", oB, redNow, rollScale)}
      {block("redis", redis)}
      {scan !== null && (() => {
        const x = 0.4 + scan * 9.2;
        const pts = [p(x, 0.4, 0.7), p(x, 6.6, 0.7), p(x, 6.6, 3.6), p(x, 0.4, 3.6)];
        return <polygon points={poly(pts)} fill={P.line} fillOpacity={0.12} stroke={P.line} strokeWidth={2} />;
      })()}
      {tick(oA, "tA")}{tick(oB, "tB")}
      {[["web", web], ["orders ×2", oA], ["redis", redis]].map(([name, b]) => {
        const bb = b as number[];
        const [lx, ly] = p(bb[0] + 0.7, bb[1] + 0.7, bb[2] + bb[5] * (name === "orders ×2" ? rollScale : 1) + 0.25);
        return (
          <g key={name as string} opacity={draw}>
            <rect x={lx - 62} y={ly - 46} width={124} height={30} fill={P.bg} stroke={P.line} strokeWidth={1.6} />
            <text x={lx} y={ly - 25} textAnchor="middle" fontSize={17} fill={P.line} letterSpacing={2}>{(name as string).toUpperCase()}</text>
          </g>
        );
      })}
    </svg>
  );
};

/** Five gates as a section, with a token that travels left to right. stopAt = gate index where it is refused. */
export const Gates: React.FC<{ w?: number; t: number; stopAt?: number | null; lit?: number }> = ({ w = 1500, t, stopAt = null, lit = 0 }) => {
  const P = usePal();
  const names = ["READ ALLOWLIST", "DENY RULES", "TYPED PATCH", "SPOKEN CONSENT", "DRY RUN + VERIFY"];
  const x0 = 120, x1 = w - 120, gx = names.map((_, i) => x0 + 160 + i * ((x1 - x0 - 320) / 4));
  const end = stopAt !== null ? gx[stopAt] - 30 : x1;
  const tx = x0 + (end - x0) * t;
  const refused = stopAt !== null && t >= 1;
  return (
    <svg width={w} height={300} viewBox={`0 0 ${w} 300`}>
      <line x1={x0} y1={120} x2={x1} y2={120} stroke={P.line} strokeWidth={2} strokeDasharray="10 8" />
      {gx.map((x, i) => {
        const passed = stopAt === null ? lit > i : false;
        const blockedHere = refused && stopAt === i;
        const c = blockedHere ? P.red : passed ? P.green : P.line;
        return (
          <g key={i}>
            <rect x={x - 14} y={30} width={28} height={68} fill="url(#gh)" stroke={c} strokeWidth={2.4} />
            <rect x={x - 14} y={142} width={28} height={68} fill="url(#gh)" stroke={c} strokeWidth={2.4} />
            {blockedHere && <path d={`M${x - 14} 106 l28 28 m0 -28 l-28 28`} stroke={P.red} strokeWidth={5} />}
            <text x={x} y={250} textAnchor="middle" fontSize={26} fontWeight={700} fill={c}>G{i + 1}</text>
            <text x={x} y={280} textAnchor="middle" fontSize={16} fill={P.muted} letterSpacing={1.5}>{names[i]}</text>
          </g>
        );
      })}
      <defs>
        <pattern id="gh" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="7" height="7" fill={P.fill3} /><path d="M0 0V7" stroke={P.line} strokeWidth="1.3" opacity=".5" />
        </pattern>
      </defs>
      <g transform={`translate(${tx},120)`}>
        <rect x={-15} y={-15} width={30} height={30} transform="rotate(45)" fill={refused ? P.red : P.line} />
      </g>
    </svg>
  );
};
