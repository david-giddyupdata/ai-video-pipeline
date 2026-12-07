import React from 'react';
import {prog, TOKENS} from './kit';
import type {OpeningArtAside} from './OpeningArt';

// R397 (Build an Interactive Dashboard's "A chart is only as good as the data under it", David's pick: chart 2 of
// research/overlay_build/qs1a_open/intro_ideas_r1, "PREVIEW_2_tilt_chips_r1.mp4 - I prefer this one."): a line chart in
// the house panel, tilted flat in its own plane, fades in and rises; its gold line draws left to right with a green
// arrow as its front, and once drawn the arrow keeps nudging upward. Ported from that preview's QS1AIntroPreview.tsx
// (ChartPiece, kind 'tilt'), its own exit left to OpeningArt's (a fade and a small shrink over the item's outS). Drawn by
// OpeningArt as the piece tilt_chart: a.size is the chart's width, a.drawS the line's drawing [from, to] in seconds from
// its word (TILT_DRAW_S when absent).

export const TILT_DRAW_S: [number, number] = [0.5, 3.0];   // the preview's 9.0 to 11.5 s, its word at 8.5 s
export const TILT_IN_S = 0.6;                              // the fade in and rise
export const TILT_ASPECT = 0.72;                           // the chart's height, of its width

const B = TOKENS.color.brand;
const GREEN = '#3cc35a', GREEN_DARK = '#155d27';
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;

// A monthly series that dips and climbs, ending on its high (the shape of a trend, not real data).
// The piece's own field (the stage passes it through; OpeningArtAside itself is unchanged).
type TiltAside = OpeningArtAside & {drawS?: [number, number]};

const SERIES = [0.16, 0.24, 0.2, 0.31, 0.27, 0.4, 0.36, 0.5, 0.47, 0.6, 0.7, 0.9];

// t: seconds since the piece's word.
export const TiltChart: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const W = a.size, H = W * TILT_ASPECT;
  const [d0, d1] = (a as TiltAside).drawS ?? TILT_DRAW_S;
  const fin = prog(t, 0, TILT_IN_S);
  const px0 = 46, px1 = W - 40, py0 = H - 44, py1 = 34;
  const pts = SERIES.map((v, i) => [lerp(px0, px1, i / (SERIES.length - 1)), lerp(py0, py1, v)] as [number, number]);
  // the line drawn to progress p, eased, its front interpolated between points
  const p = prog(t, d0, d1 - d0) * (SERIES.length - 1);
  const k = Math.min(SERIES.length - 2, Math.floor(p)), f = p - k;
  const front: [number, number] = [lerp(pts[k][0], pts[k + 1][0], f), lerp(pts[k][1], pts[k + 1][1], f)];
  const drawn = [...pts.slice(0, k + 1), front];
  const dir = Math.atan2(pts[k + 1][1] - pts[k][1], pts[k + 1][0] - pts[k][0]);
  const done = t > d1;
  const bob = done ? Math.sin((t - d1) * 4.2) * 5 - 4 * prog(t, d1, 0.4) : 0;   // the arrow keeps nudging up
  const glow = done ? 0.5 + 0.5 * Math.sin((t - d1) * 4.2) : 0.6;
  const line = drawn.map((q, i) => `${i ? 'L' : 'M'}${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join(' ');
  const area = `${line} L${front[0].toFixed(1)} ${py0} L${px0} ${py0} Z`;
  const as = 34;
  return (
    <div style={{position: 'absolute', left: a.cx - W / 2, top: a.cy - H / 2 + lerp(24, 0, fin), width: W, height: H,
      opacity: fin, transform: `rotate(${lerp(-4, -10, fin)}deg)`, transformOrigin: '50% 50%',
      filter: 'drop-shadow(0 14px 18px rgba(0,0,0,0.38))'}}>
      <svg width={W} height={H} style={{overflow: 'visible'}}>
        <defs>
          <linearGradient id="tiltChartArea" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor={B.gold} stopOpacity={0.38} />
            <stop offset="1" stopColor={B.gold} stopOpacity={0.02} />
          </linearGradient>
        </defs>
        <rect x={2} y={2} width={W - 4} height={H - 4} rx={16} fill={B.brown} stroke={B.mutedGold} strokeWidth={3} />
        {[0.25, 0.5, 0.75, 1].map((g) => (
          <line key={g} x1={px0} x2={px1} y1={lerp(py0, py1, g)} y2={lerp(py0, py1, g)} stroke={B.gold} strokeOpacity={0.16}
            strokeWidth={2} />
        ))}
        <line x1={px0} y1={py1 - 6} x2={px0} y2={py0} stroke={B.gold} strokeWidth={3} strokeLinecap="round" />
        <line x1={px0} y1={py0} x2={px1 + 6} y2={py0} stroke={B.gold} strokeWidth={3} strokeLinecap="round" />
        {pts.map((q, i) => (
          <line key={i} x1={q[0]} x2={q[0]} y1={py0} y2={py0 + 8} stroke={B.gold} strokeOpacity={0.5} strokeWidth={2} />
        ))}
        <path d={area} fill="url(#tiltChartArea)" />
        <path d={line} fill="none" stroke={B.gold} strokeWidth={7} strokeLinecap="round" strokeLinejoin="round" />
        <g transform={`translate(${front[0]} ${front[1] + bob}) rotate(${(dir * 180) / Math.PI})`}>
          <circle r={as * 1.1} fill={GREEN} opacity={0.14 * glow} />
          <path d={`M${as} 0 L${-as * 0.7} ${-as * 0.78} L${-as * 0.35} 0 L${-as * 0.7} ${as * 0.78} Z`} fill={GREEN}
            stroke={GREEN_DARK} strokeWidth={3} strokeLinejoin="round" />
        </g>
      </svg>
    </div>
  );
};
