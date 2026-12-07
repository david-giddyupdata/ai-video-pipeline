import React from 'react';
import {MOTION, prog, TOKENS} from './kit';
import type {OpeningArtAside} from './OpeningArt';

// R396 (Upload Files to S3's "A manifest", David's pick: idea B of research/overlay_build/qs1bs3/intro_ideas_r1, "just have
// the feather writing"): a flat parchment scroll between two rolls pops in, and a quill with no hand writes lines of
// cursive scribble on it, its nib on the ink's growing end, lifting between words and sweeping back between lines; after
// the last line it lifts and rests. Ported from that preview's S3IntroPreview.tsx (scriptLine, writeLine, DrawnQuill)
// with its QuillHand dropped. Drawn by OpeningArt as the piece quill_scroll: a.size is the scroll's width, a.lines each
// line's writing span [from, to] in seconds from its word (QUILL_LINES_S when absent; stage.OPENING_ART's min_s counts
// the last line's end, T7's 2 s and the exit). The pen's moments are this file's: tools that follow the nib (the scratch
// sound, research/overlay_build/qs1bs3/opening_r6) take them from scriptLine and writeLine.

export const QUILL_LINES_S: [number, number][] = [[0.18, 1.08], [1.23, 2.08], [2.23, 3.08], [3.23, 3.83]];
export const QUILL_ASPECT = 0.86;                  // the scroll's height, of its width
export const QUILL_SCALE = 0.8;                    // the quill's size against its drawing (262 px from nib to feather tip)

const B = TOKENS.color.brand;
const PARCH = '#f1e3c4', PARCH_DARK = '#dcc597', INK = '#2b1a0e';
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
const clamp01 = (x: number) => Math.min(1, Math.max(0, x));

// A seeded random in 0..1, so every render draws the same script.
const rnd = (seed: number) => {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};

type Pt = [number, number];
// One line of "handwriting": words of loops (a prolate cycloid, loop heights varied, now and then a tall one), with lifts
// between words. Returns the strokes (each a polyline) in the scroll's own pixels. GOTCHAS: the loop's x-swing must beat
// its advance, or it reads as "www".
export const scriptLine = (x0: number, y0: number, len: number, seed: number): Pt[][] => {
  const r = 3.1;
  const strokes: Pt[][] = [];
  let x = x0, w = 0;
  while (x < x0 + len - 20) {
    const loops = 2 + Math.floor(rnd(seed + w * 7.3) * 4);
    const pts: Pt[] = [];
    const steps = loops * 24;
    const sx = x;
    for (let j = 0; j <= steps; j++) {
      const th = (j / 24) * 2 * Math.PI;
      const li = Math.floor(j / 24);
      const tall = rnd(seed + w * 13.1 + li * 3.7) > 0.72 ? 2.3 : 1;
      const d = (5.6 + rnd(seed + w * 5.9 + li * 1.3) * 2.4) * (Math.cos(th) > 0 ? tall : 1);
      const y = y0 - d * Math.cos(th) - (j / steps) * 2;
      pts.push([sx + r * th - 7.4 * Math.sin(th) + (y0 - y) * 0.38, y]);   // loops at the top, slanted forward
    }
    strokes.push(pts);
    x = pts[pts.length - 1][0] + 13 + rnd(seed + w) * 6;
    w++;
  }
  return strokes;
};

const strokeLen = (s: Pt[]) => s.reduce((a, p, i) => (i ? a + Math.hypot(p[0] - s[i - 1][0], p[1] - s[i - 1][1]) : 0), 0);

// The script drawn up to progress p (0..1 of the line's ink, the lifts between words taking a fixed share), and where the
// nib is: on the ink's growing end (lift 0), or in the air between words (lift above 0).
export const writeLine = (strokes: Pt[][], p: number) => {
  const lens = strokes.map(strokeLen);
  const gaps = strokes.map((s, i) => (i ? Math.hypot(s[0][0] - strokes[i - 1][strokes[i - 1].length - 1][0],
    s[0][1] - strokes[i - 1][strokes[i - 1].length - 1][1]) * 1.6 : 0));
  const total = lens.reduce((a, b) => a + b, 0) + gaps.reduce((a, b) => a + b, 0);
  let left = clamp01(p) * total;
  const drawn: Pt[][] = [];
  let tip: Pt = strokes[0][0];
  for (let i = 0; i < strokes.length; i++) {
    if (gaps[i] > 0) {
      if (left < gaps[i]) {
        const a = strokes[i - 1][strokes[i - 1].length - 1], b = strokes[i][0], k = left / gaps[i];
        tip = [lerp(a[0], b[0], k), lerp(a[1], b[1], k)];
        return {drawn, tip, lift: Math.sin(Math.PI * k)};
      }
      left -= gaps[i];
    }
    const s = strokes[i];
    if (left >= lens[i]) {
      drawn.push(s);
      left -= lens[i];
      tip = s[s.length - 1];
      continue;
    }
    const part: Pt[] = [s[0]];
    for (let j = 1; j < s.length; j++) {
      const seg = Math.hypot(s[j][0] - s[j - 1][0], s[j][1] - s[j - 1][1]);
      if (left <= seg) {
        const k = seg ? left / seg : 0;
        part.push([lerp(s[j - 1][0], s[j][0], k), lerp(s[j - 1][1], s[j][1], k)]);
        break;
      }
      part.push(s[j]);
      left -= seg;
    }
    drawn.push(part);
    tip = part[part.length - 1];
    return {drawn, tip, lift: 0};
  }
  return {drawn, tip, lift: 0};
};

// The scroll's own pixels for a width W: the sheet between two rolls, and each line's start, baseline and length.
export const scrollLayout = (W: number, n: number) => {
  const H = W * QUILL_ASPECT;
  const sx0 = W * 0.08, sx1 = W * 0.92, sy0 = H * 0.13, sy1 = H * 0.86, rollR = H * 0.06;
  const lineY = [...Array(n)].map((_, i) => sy0 + rollR + 38 + i * ((sy1 - sy0 - 2 * rollR - 60) / Math.max(1, n - 1)));
  const lens = [...Array(n)].map((_, i) => (sx1 - sx0 - 70) * (i === n - 1 ? 0.55 : 0.8 - 0.05 * (i % 2)));
  const scripts = lineY.map((y, i) => scriptLine(sx0 + 34, y, lens[i], 17 + i * 31));
  return {H, sx0, sx1, sy0, sy1, rollR, lineY, scripts};
};

const poly = (s: Pt[]) => s.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' ');

// The quill alone, drawn with the nib's tip at (0, 0) and the shaft along +x (the caller turns it to lean up and to the
// right): the bare shaft by the nib (where the hand held it in the preview), then the feather, which sways a little.
const VANE_TOP = 'M70 -1 C112 -36 196 -44 262 -10 L262 -2 C210 -12 140 -8 70 -1 Z';
const VANE_LOW = 'M86 1 C130 24 206 26 262 6 L262 1 C206 12 140 10 86 1 Z';
const Quill: React.FC<{sway: number}> = ({sway}) => (
  <g>
    <g transform={`rotate(${sway} 30 0)`}>
      <line x1={8} y1={0} x2={262} y2={0} stroke={B.brown} strokeWidth={5} strokeLinecap="round" />
      <path d={VANE_TOP} fill="#fbf7ee" stroke={B.brown} strokeWidth={4} strokeLinejoin="round" />
      <path d={VANE_LOW} fill="#efe6d4" stroke={B.brown} strokeWidth={4} strokeLinejoin="round" />
      {[0, 1, 2, 3, 4, 5, 6].map((i) => (
        <line key={i} x1={104 + i * 22} y1={-3} x2={122 + i * 22} y2={-22 - Math.sin((i / 6) * Math.PI) * 8}
          stroke="#cdbfa4" strokeWidth={2.5} strokeLinecap="round" />
      ))}
    </g>
    <path d="M0 0 L30 -6 L36 0 L30 6 Z" fill={INK} stroke={B.brown} strokeWidth={2} strokeLinejoin="round" />
  </g>
);

// Where the nib is at t (seconds from the piece's word) and how far it's lifted (0 on the sheet), and the ink drawn.
export const quillState = (scripts: Pt[][][], spans: [number, number][], t: number) => {
  let tip: Pt = scripts.length ? scripts[0][0][0] : [0, 0];
  let lift = 0.6;
  const inks: Pt[][][] = [];
  spans.forEach(([a, b], i) => {
    if (t < a) {
      return;
    }
    const w = writeLine(scripts[i], (t - a) / (b - a));
    inks.push(w.drawn);
    if (t <= b) {
      tip = w.tip;
      lift = w.lift;
    } else {
      // after the line: the pen hops back to the next line's start (or lifts and rests above the last word)
      const nxt = i + 1 < spans.length ? scripts[i + 1][0][0] : null;
      const end = w.tip;
      if (nxt && t < spans[i + 1][0]) {
        const k = prog(t, b, spans[i + 1][0] - b);
        tip = [lerp(end[0], nxt[0], k), lerp(end[1], nxt[1], k)];
        lift = Math.sin(Math.PI * k);
      } else if (!nxt) {
        tip = end;
        lift = prog(t, b, 0.3);
      }
    }
  });
  return {tip, lift, inks};
};

export const QuillScroll: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const W = a.size;
  const spans = a.lines ?? QUILL_LINES_S;
  const {H, sx0, sx1, sy0, sy1, rollR, lineY, scripts} = scrollLayout(W, spans.length);
  const d = MOTION.pop.durationS, peak = MOTION.pop.peakScale;       // David's pop (AvatarStage's AsidePop)
  const up = prog(t, 0, d * 0.57), settle = prog(t, d * 0.57, d * 0.43);
  const {tip, lift, inks} = quillState(scripts, spans, t);
  const sway = Math.sin(t * 9.0) * 2.2 + (tip[1] % 7) * 0.12;
  const turn = -58 + (tip[1] - (lineY[0] ?? 0)) * 0.02 + Math.sin(t * 6.3) * 1.2;
  const liftPx = lift * 10;
  const roll = (y: number) => (
    <g>
      <rect x={sx0 - 16} y={y - rollR} width={sx1 - sx0 + 32} height={rollR * 2} rx={rollR} fill={PARCH_DARK} stroke={B.brown}
        strokeWidth={4} />
      <line x1={sx0} y1={y - rollR * 0.35} x2={sx1} y2={y - rollR * 0.35} stroke="#efe0bd" strokeWidth={4} strokeLinecap="round" />
      {[sx0 - 16, sx1 + 16].map((x, i) => (
        <g key={i}>
          <ellipse cx={x} cy={y} rx={rollR * 0.55} ry={rollR} fill={PARCH} stroke={B.brown} strokeWidth={4} />
          <path d={`M${x} ${y} m-${rollR * 0.18} 0 a${rollR * 0.2} ${rollR * 0.35} 0 1 1 ${rollR * 0.36} 0`} fill="none"
            stroke={B.mutedGold} strokeWidth={2.5} />
        </g>
      ))}
    </g>
  );
  const pen = `rotate(${turn}) scale(${QUILL_SCALE + lift * 0.03})`;
  return (
    <div style={{position: 'absolute', left: a.cx - W / 2, top: a.cy - H / 2, width: W, height: H, opacity: Math.min(1, up * 2.5),
      transform: `scale(${0.3 + (peak - 0.3) * up - (peak - 1) * settle})`, transformOrigin: '50% 60%',
      filter: 'drop-shadow(0 12px 16px rgba(0,0,0,0.35))'}}>
      <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
        <path d={`M${sx0} ${sy0} H${sx1} V${sy1} H${sx0} Z`} fill={PARCH} stroke={B.brown} strokeWidth={4} />
        <path d={`M${sx0 + 10} ${sy0 + 6} H${sx1 - 10}`} stroke={PARCH_DARK} strokeWidth={6} opacity={0.6} />
        <path d={`M${sx0 + 10} ${sy1 - 6} H${sx1 - 10}`} stroke={PARCH_DARK} strokeWidth={6} opacity={0.6} />
        {inks.map((line, i) => line.map((s, j) => (
          <path key={`${i}-${j}`} d={poly(s)} fill="none" stroke={INK} strokeWidth={4.2} strokeLinecap="round"
            strokeLinejoin="round" />
        )))}
        {roll(sy0)}
        {roll(sy1)}
        {/* the quill's shadow on the sheet, further off as it lifts, then the quill: its nib on the tip */}
        <g transform={`translate(${tip[0] + 6 + liftPx * 0.6} ${tip[1] + 10 + liftPx}) ${pen}`} opacity={0.18}>
          <path d={VANE_TOP} fill="#000" />
          <path d={VANE_LOW} fill="#000" />
          <line x1={0} y1={0} x2={262} y2={0} stroke="#000" strokeWidth={5} strokeLinecap="round" />
        </g>
        <g transform={`translate(${tip[0]} ${tip[1] - liftPx}) ${pen}`}>
          <Quill sway={sway} />
        </g>
      </svg>
    </div>
  );
};
