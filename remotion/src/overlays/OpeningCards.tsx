import React from 'react';
import {evolvePath} from '@remotion/paths';
import {AbsoluteFill, Img, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Box, FONT, TOKENS, lh, prog, rgba} from './kit';
import {CopperTideCard} from './CopperTideCard';

// Opening-card samples (2026-10-27, docs/OVERLAY_IDEAS_qs1b_r1.md): new designs for the "Amazon Quick Series" card,
// replacing SeriesCard.tsx's copy of the Motion Array card (David: "too close to the motion-graphics one" he used).
// Same layer as SeriesCard (t0, t1, title, lines, box) so the stage can take either; like it, every part's state is a
// function of tau = min(t - t0, t1 - t), so the exit is the entrance played backwards. Text lands only once the panel
// under it is opaque (G7), so 7:1 holds on every frame it shows (G6).
//   * journey (O1): a track with a stop per part of the journey. Dropped after Fable's review (unlabelled stops say
//     nothing at 56 px in this box, the list grows, unlit stops tease unreleased videos); kept for the record.
//   * pipe (O4): SourceFlow's pipe runs in from the frame's right edge, water flows, the panel fills like a tank.
//   * tiles (O2): the panel assembles from small tiles in the brand colours that flip in a diagonal wave and settle
//     to the panel's brown, leaving a strip of coloured tiles along its foot.
// `titleFont`: Segoe UI (G11) or Berlin Sans FB Demi, which R243 keeps for the series name (David's call).
// Round 2 (David on round 1: O4's Berlin Sans title over the regular line, yes; none of the backgrounds; he liked the
// Motion Array card's wave, blending and depth, which these must not copy): four backgrounds, Berlin title always.
//   * aurora: a ribbon of light whose top edge is a moving wave, rising across the card's foot to its right edge,
//     the brand's teal into gold into copper along its length, a curtain of rays hanging from it; it draws on from
//     the left.
//   * liquid: sunset colour (dusk blue, coral, amber) in slow blended blobs filling the card, under a dark glass plate
//     that carries the words and shows the colour faintly, as frosted glass would.
//   * tide: translucent waves in night-sea blues rise through the card's foot, their swell settling like a signal,
//     higher at the right where there are no words; the front crest is a line of data points.
//   * sheen: a deep brown-to-copper card that a wave-shaped fold of light glides across, coming to rest at the right.
// Their own motion (a wave travelling, blobs drifting) runs on drift(tau): real time through the entrance, easing to
// rest at the span's middle, so it too is a function of tau and the exit replays the entrance. `hideText` draws
// everything but the words (for measuring what is right behind them, G6).
// Round 3 (David, 2026-10-27, from Claude Desktop's options page: "I like option 1. Copper Tide."):
//   * copperTide: CopperTideCard.tsx, a line-for-line port of that page's option 1 (its own clock: t from t0, the
//     page's entrance clock ending at t1; the module comment there).

export type OpeningVariant = 'journey' | 'pipe' | 'tiles' | 'aurora' | 'liquid' | 'tide' | 'sheen' | 'copperTide';
export const OPENING_VARIANTS: readonly OpeningVariant[] = ['journey', 'pipe', 'tiles', 'aurora', 'liquid', 'tide',
  'sheen', 'copperTide'];
export type OpeningCardLayer = {t0: number; t1: number; title: string; lines: string[]; box: Box;
  variant: OpeningVariant; titleFont?: 'segoe' | 'berlin'; stops?: number; current?: number; hideText?: boolean};
export type OpeningCardProps = {durationInFrames: number; fps: number; width: number; height: number;
  still?: string; layer: OpeningCardLayer};

const C = TOKENS.color.variant.dark;
const ACCENT = TOKENS.color.accent;
const TITLE_PX = 60;               // G3: a heading at least 60
const LINE_PX = 56;                // tokens: body and labels at least 56
const PAD = 28, RADIUS = 18;
const BERLIN: React.CSSProperties = {fontFamily: '"Berlin Sans FB", Inter, sans-serif', fontWeight: 600};
const titleStyle = (o: OpeningCardLayer): React.CSSProperties => (o.titleFont === 'berlin' ? BERLIN : FONT.heading);

// The two lines of text, each landing on its own progress (0..1): the series name, then the video's line.
const Words: React.FC<{o: OpeningCardLayer; title: number; line: number; top: number; left?: number;
  ink?: {title: string; line: string}}> = ({o, title, line, top, left = PAD, ink = {title: C.heading, line: C.body}}) =>
  o.hideText ? null : (
    <>
      <div style={{position: 'absolute', left, top, ...titleStyle(o), fontSize: TITLE_PX, lineHeight: lh(TITLE_PX),
        color: ink.title, whiteSpace: 'nowrap', opacity: title, transform: `translateY(${(1 - title) * 14}px)`}}>
        {o.title}</div>
      <div style={{position: 'absolute', left, top: top + Math.round(TITLE_PX * 1.15) + 10, opacity: line,
        transform: `translateY(${(1 - line) * 14}px)`}}>
        {o.lines.map((l, i) => (
          <div key={i} style={{...FONT.body, fontSize: LINE_PX, lineHeight: lh(LINE_PX), color: ink.line,
            whiteSpace: 'nowrap'}}>{l}</div>
        ))}
      </div>
    </>
  );

const Journey: React.FC<{o: OpeningCardLayer; tau: number}> = ({o, tau}) => {
  const {w, h} = o.box;
  const stops = o.stops ?? 4, current = o.current ?? 0;
  const panel = prog(tau, 0, 0.35);
  const title = prog(tau, 0.15, 0.4);
  const track = prog(tau, 0.4, 0.8);
  const line = prog(tau, 1.2, 0.4);
  const top = 12, titleH = Math.round(TITLE_PX * 1.15);
  const trackY = top + titleH + 23, lineTop = trackY + 32;    // room between the title, the stops and the line
  const x0 = PAD + 20, x1 = w - PAD - 20;
  const xs = Array.from({length: stops}, (_, i) => x0 + ((x1 - x0) * i) / Math.max(1, stops - 1));
  return (
    <div style={{position: 'absolute', left: o.box.x, top: o.box.y, width: w, height: h,
      opacity: panel, transform: `translateY(${(1 - panel) * TOKENS.motion.risePx}px)`}}>
      <div style={{position: 'absolute', inset: 0, borderRadius: RADIUS, background: C.panel,
        boxShadow: `inset 0 0 0 2px ${rgba(C.rule, 0.55)}`}} />
      <div style={{position: 'absolute', left: PAD, top, ...titleStyle(o), fontSize: TITLE_PX, lineHeight: lh(TITLE_PX),
        color: C.heading, whiteSpace: 'nowrap', clipPath: `inset(-10% ${(1 - title) * 100}% -10% 0)`}}>{o.title}</div>
      <svg width={w} height={h} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
        <line x1={x0} y1={trackY} x2={x0 + (x1 - x0) * track} y2={trackY} stroke={C.muted} strokeWidth={5}
          strokeLinecap="round" />
        {xs.map((x, i) => {
          const reach = 0.4 + 0.8 * ((x - x0) / Math.max(1, x1 - x0));     // when the line arrives here
          const shown = prog(tau, reach, 0.15);
          if (shown <= 0) {
            return null;
          }
          const done = i < current, here = i === current;
          const lit = here ? prog(tau, 1.25, 0.2) : 0;
          const tick = done ? prog(tau, reach + 0.15, 0.25) : 0;
          const pulse = here ? Math.max(0, Math.min(1, (tau - 1.3) / 0.6)) : 0;
          const r = here ? 17 : 13;
          return (
            <g key={i} transform={`translate(${x} ${trackY}) scale(${0.6 + 0.4 * shown})`} opacity={shown}>
              {here && pulse > 0 && pulse < 1 ? (
                <circle r={r + 16 * pulse} fill="none" stroke={ACCENT} strokeWidth={3} opacity={1 - pulse} />
              ) : null}
              <circle r={r} fill={here ? rgba(ACCENT, lit) : done ? C.muted : C.panel}
                stroke={here ? '#ffffff' : C.muted} strokeWidth={here ? 3 : 4} />
              {done ? (
                <path d="M -6 0 L -1.5 5 L 7 -5" fill="none" stroke={C.panel} strokeWidth={3.5}
                  strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1}
                  strokeDashoffset={1 - tick} />
              ) : null}
            </g>
          );
        })}
      </svg>
      <div style={{position: 'absolute', left: PAD, top: lineTop, opacity: line,
        transform: `translateY(${(1 - line) * 14}px)`}}>
        {o.lines.map((l, i) => (
          <div key={i} style={{...FONT.body, fontSize: LINE_PX, lineHeight: lh(LINE_PX), color: C.body,
            whiteSpace: 'nowrap'}}>{l}</div>
        ))}
      </div>
    </div>
  );
};

// O4: SourceFlow's tube (gold wall, dark bore, the water colour) from the frame's right edge into the card's side;
// the water runs in and the card fills from the bottom with a wave on its surface, settling to the opaque panel.
const PIPE = 44, WALL = 6;
const Pipe: React.FC<{o: OpeningCardLayer; tau: number; frameW: number}> = ({o, tau, frameW}) => {
  const {x, y, w, h} = o.box;
  const tube = prog(tau, 0, 0.5);
  const water = prog(tau, 0.3, 0.5);
  const fill = prog(tau, 0.7, 0.6);
  const outline = prog(tau, 0.5, 0.25);
  // the tube is the card's top rail, running on off the frame's right edge: the card is "plugged in" to its source
  const pipeY = y;
  const d = `M ${frameW + PIPE} ${pipeY} L ${x + 24} ${pipeY}`;
  const level = h * (1 - fill);                                     // the surface, px from the card's top
  const wave = 9 * Math.sin(Math.PI * fill) * (1 - fill * 0.4);     // gone by the time the card is full
  const pts: string[] = [];
  for (let i = 0; i <= 24; i++) {
    const px = (w * i) / 24;
    const py = Math.max(0, Math.min(h, level + wave * Math.sin(i / 2.2 + tau * 9)));
    pts.push(`${px.toFixed(1)}px ${py.toFixed(1)}px`);
  }
  const clip = fill >= 1 ? 'none' : `polygon(${pts.join(', ')}, ${w}px ${h}px, 0px ${h}px)`;
  return (
    <>
      <div style={{position: 'absolute', left: x, top: y, width: w, height: h}}>
        {/* the tank's outline, then its contents rising: water colour at the surface, the panel's brown below */}
        <div style={{position: 'absolute', inset: 0, borderRadius: RADIUS, opacity: outline,
          boxShadow: `inset 0 0 0 2px ${rgba(C.rule, 0.8)}`, background: rgba(C.panel, 0.25)}} />
        <div style={{position: 'absolute', inset: 0, borderRadius: RADIUS, overflow: 'hidden', clipPath: clip}}>
          <div style={{position: 'absolute', inset: 0, background: C.panel}} />
          <div style={{position: 'absolute', left: 0, right: 0, top: Math.max(0, level - 14), height: 14 + 8,
            background: `linear-gradient(${C.water}, ${rgba(C.water, 0)})`, opacity: 0.7 * (1 - fill)}} />
        </div>
        <div style={{position: 'absolute', inset: 0, borderRadius: RADIUS, opacity: fill,
          boxShadow: `inset 0 0 0 2px ${rgba(C.rule, 0.55)}`}} />
        <Words o={o} title={prog(tau, 1.35, 0.35)} line={prog(tau, 1.55, 0.35)} top={PIPE / 2 + 12} />
      </div>
      {/* the rail over the card's top edge (drawn last, so the card's fill never covers it) */}
      <svg width={frameW + 2 * PIPE} height={1080} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
        <path d={d} fill="none" stroke={C.rule} strokeWidth={PIPE} strokeLinecap="round" {...evolvePath(tube, d)} />
        <path d={d} fill="none" stroke={C.well} strokeWidth={PIPE - 2 * WALL} strokeLinecap="round" {...evolvePath(tube, d)} />
        <path d={d} fill="none" stroke={C.water} strokeWidth={PIPE - 2 * WALL - 8} strokeLinecap="round"
          {...evolvePath(water, d)} />
      </svg>
    </>
  );
};

// O2: tiles in a grid over the card, each flipping in (a diagonal wave from the left) in a brand colour, then turning
// to the panel's brown in a second wave; the foot row keeps its colours as a strip. Text after the panel is whole.
const TILE = 41;
const BRAND = [TOKENS.color.variant.dark.mapLines, '#7b4622', '#335964', C.muted, C.water];
const Tiles: React.FC<{o: OpeningCardLayer; tau: number}> = ({o, tau}) => {
  const {x, y, w, h} = o.box;
  const cols = Math.round(w / TILE), rows = Math.round(h / TILE);
  const tw = w / cols, th = h / rows;
  const cells: React.ReactNode[] = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const k = (c + r * 1.6) / (cols + rows * 1.6);                 // the wave's order, left to right, top first
      const flipIn = prog(tau, 0.05 + 0.65 * k, 0.28);
      const foot = r === rows - 1;
      const settle = foot ? 0 : prog(tau, 0.75 + 0.45 * k, 0.25);
      if (flipIn <= 0) {
        continue;
      }
      const colour = BRAND[(c * 7 + r * 3) % BRAND.length];
      cells.push(
        <div key={`${r}-${c}`} style={{position: 'absolute', left: c * tw, top: foot ? r * th + th * 0.58 : r * th,
          width: tw + 0.6, height: foot ? th * 0.42 : th + 0.6, background: C.panel,
          transform: `perspective(400px) rotateX(${(1 - flipIn) * 90}deg)`, opacity: flipIn}}>
          {/* the tile's colour fades into the panel's brown in the second wave (a fade, not a second flip) */}
          <div style={{position: 'absolute', inset: 0, background: colour, opacity: 1 - settle}} />
        </div>,
      );
    }
  }
  const whole = prog(tau, 1.2, 0.2);    // every tile above the foot has settled: the panel is opaque behind the text
  return (
    <div style={{position: 'absolute', left: x, top: y, width: w, height: h, borderRadius: RADIUS, overflow: 'hidden'}}>
      <div style={{position: 'absolute', inset: 0, background: C.panel, opacity: whole}} />
      {cells}
      <div style={{position: 'absolute', inset: 0, borderRadius: RADIUS, opacity: whole,
        boxShadow: `inset 0 0 0 2px ${rgba(C.rule, 0.55)}`}} />
      <Words o={o} title={prog(tau, 1.35, 0.35)} line={prog(tau, 1.55, 0.35)} top={14} />
    </div>
  );
};

// ---- round 2: the backgrounds (module comment) ----

// The backgrounds' own motion clock (s): real time through the entrance, then easing over `ease` s to rest at the
// span's middle (no jolt: its speed falls smoothly to 0 there), so it is a function of tau like every other part.
const drift = (tau: number, o: OpeningCardLayer, ease = 1.2) => {
  const half = (o.t1 - o.t0) / 2;
  const a = Math.max(0, half - ease), r = half - a;
  if (tau <= a || r <= 0) {
    return Math.min(tau, half);
  }
  return a + ((2 * r) / Math.PI) * Math.sin((Math.PI / 2) * Math.min(1, (tau - a) / r));
};
const TWO_PI = 2 * Math.PI;
// A wave's offset at x: two sines (wavelengths l1, l2 px) travelling in opposite directions (v1, v2 rad per drift s)
const wave = (x: number, d: number, amp: number, l1: number, l2: number, v1: number, v2: number, ph = 0) =>
  amp * (0.62 * Math.sin((TWO_PI * x) / l1 - v1 * d + ph) + 0.38 * Math.sin((TWO_PI * x) / l2 + v2 * d + 1.7 * ph));
const poly = (pts: [number, number][]) =>
  pts.map(([px, py], i) => `${i ? 'L' : 'M'} ${px.toFixed(1)} ${py.toFixed(1)}`).join(' ');
const across = (w: number, step = 6, over = 30) => {
  const xs: number[] = [];
  for (let px = -over; px <= w + over; px += step) {
    xs.push(px);
  }
  return xs;
};
// a colour mixed towards white by k (0..1): the ribbon's bright edge
const lighten = (hex: string, k: number) => {
  const v = (i: number) => parseInt(hex.slice(1 + i, 3 + i), 16);
  const m = (c: number) => Math.round(c + (255 - c) * k).toString(16).padStart(2, '0');
  return `#${m(v(0))}${m(v(2))}${m(v(4))}`;
};
const smooth = (e0: number, e1: number, v: number) => {
  const k = Math.min(1, Math.max(0, (v - e0) / (e1 - e0)));
  return k * k * (3 - 2 * k);
};
// a mask that reveals from the left: 0 hides everything, 1 shows everything, a soft leading edge between
const RevealMask: React.FC<{id: string; w: number; h: number; p: number; feather?: number}> = ({id, w, h, p, feather = 0.25}) => {
  const e = p * (1 + feather);
  return (
    <>
      <linearGradient id={`${id}g`} gradientUnits="userSpaceOnUse" x1={-40} y1={0} x2={w + 40} y2={0}>
        <stop offset={Math.max(0, Math.min(1, e - feather))} stopColor="#fff" />
        <stop offset={Math.max(0, Math.min(1, e))} stopColor="#000" />
      </linearGradient>
      <mask id={id} maskUnits="userSpaceOnUse" x={-60} y={-60} width={w + 120} height={h + 120}>
        <rect x={-60} y={-60} width={w + 120} height={h + 120} fill={`url(#${id}g)`} />
      </mask>
    </>
  );
};

// Film grain: dithers a card's soft gradients so the H.264 export doesn't band.
const Grain: React.FC<{id: string; w: number; h: number; amount: number}> = ({id, w, h, amount}) => (
  <svg width={w} height={h} style={{position: 'absolute', left: 0, top: 0, mixBlendMode: 'soft-light', opacity: amount}}>
    <filter id={id} x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves={2} seed={7} stitchTiles="stitch" />
      <feColorMatrix type="matrix" values="0.33 0.33 0.33 0 0  0.33 0.33 0.33 0 0  0.33 0.33 0.33 0 0  0 0 0 0 1" />
    </filter>
    <rect width={w} height={h} filter={`url(#${id})`} />
  </svg>
);

// The round-2 card's shell: placed, fading in on the house's rise, rounded, with a soft shadow for depth and a rim
// drawn over its contents. Children are in the card's own px.
const Shell: React.FC<{o: OpeningCardLayer; on: number; rim: string; children: React.ReactNode}> = ({o, on, rim, children}) => (
  <div style={{position: 'absolute', left: o.box.x, top: o.box.y, width: o.box.w, height: o.box.h, opacity: on,
    transform: `translateY(${(1 - on) * TOKENS.motion.risePx}px)`}}>
    <div style={{position: 'absolute', inset: 0, borderRadius: RADIUS, boxShadow: '0 14px 32px rgba(0, 0, 0, 0.38)'}} />
    <div style={{position: 'absolute', inset: 0, borderRadius: RADIUS, overflow: 'hidden', isolation: 'isolate'}}>
      {children}
    </div>
    <div style={{position: 'absolute', inset: 0, borderRadius: RADIUS, boxShadow: `inset 0 0 0 2px ${rim}`}} />
  </div>
);
const TEXT_TOP = 20;                  // the words high on the card, the colour below and to the right of them

// aurora: brand teal into gold into copper along the ribbon (GiddyUp: teal #335964, gold #d0b68b / #e4c493, copper)
const AURORA_STOPS: [number, string][] = [[0, '#14707f'], [0.25, '#2fb0b4'], [0.45, '#7fd6c4'], [0.6, '#ffe2a0'],
  [0.76, '#f7b545'], [1, '#e2702c']];
// a blur whose region is the whole card and a margin (a region from the shape's own box clips a wide soft stroke)
const Blur: React.FC<{id: string; s: number; w: number; h: number}> = ({id, s, w, h}) => (
  <filter id={id} filterUnits="userSpaceOnUse" x={-120} y={-120} width={w + 240} height={h + 240}>
    <feGaussianBlur stdDeviation={s} />
  </filter>
);
const Aurora: React.FC<{o: OpeningCardLayer; tau: number}> = ({o, tau}) => {
  const {w, h} = o.box;
  const on = prog(tau, 0, 0.4);
  const reveal = prog(tau, 0.15, 1.0);        // the ribbon draws on from the left
  const calm = prog(tau, 0.2, 1.3);           // its wave settles to its resting height
  const d = drift(tau, o);
  const u = (px: number) => Math.max(0, px) / w;
  // the near strand low along the foot, sweeping up to the top right corner; the far one lower, rising earlier
  const spine1 = (px: number) => h * (0.9 - 0.78 * Math.pow(u(px), 4.5));
  const spine2 = (px: number) => h * (1.0 - 0.64 * Math.pow(u(px), 3.3));
  const amp = 6 + 8 * (1 - calm);
  const edge1 = (px: number) => spine1(px) + wave(px, d, amp, 320, 170, 0.9, 0.55);
  const edge2 = (px: number) => spine2(px) + wave(px, d, amp * 0.8, 260, 140, 0.6, 0.8, 2.1);
  const xs = across(w);
  // a curtain hanging from an edge: strips, each fainter, smoothed by the blur
  const curtain = (edge: (px: number) => number, n: number, gap: number, op: number, fill: string, key: string) =>
    Array.from({length: n}, (_, j) => (
      <path key={`${key}${j}`} fill={fill} opacity={op * Math.pow(1 - j / n, 1.15)}
        d={`${poly(xs.map((px) => [px, edge(px) + j * gap]))} ${poly(xs.slice().reverse().map((px) =>
          [px, edge(px) + (j + 1) * gap]) as [number, number][]).replace('M', 'L')} Z`} />
    ));
  const line1 = poly(xs.map((px) => [px, edge1(px)]));
  const line2 = poly(xs.map((px) => [px, edge2(px)]));
  return (
    <Shell o={o} on={on} rim={rgba('#8fc1cc', 0.35)}>
      <div style={{position: 'absolute', inset: 0, background: 'linear-gradient(160deg, #0b161a 0%, #0d1b20 55%, #0a1417 100%)'}} />
      <svg width={w} height={h} style={{position: 'absolute', left: 0, top: 0, mixBlendMode: 'screen'}}>
        <defs>
          <linearGradient id="aurG" gradientUnits="userSpaceOnUse" x1={0} y1={h} x2={w} y2={h * 0.2}>
            {AURORA_STOPS.map(([k, c]) => <stop key={k} offset={k} stopColor={c} />)}
          </linearGradient>
          <linearGradient id="aurG2" gradientUnits="userSpaceOnUse" x1={0} y1={h} x2={w} y2={h * 0.2}>
            {AURORA_STOPS.map(([k, c]) => <stop key={k} offset={Math.min(1, k * 0.7 + 0.25)} stopColor={c} />)}
          </linearGradient>
          <linearGradient id="aurE" gradientUnits="userSpaceOnUse" x1={0} y1={h} x2={w} y2={h * 0.2}>
            {AURORA_STOPS.map(([k, c]) => <stop key={k} offset={k} stopColor={lighten(c, 0.45)} />)}
          </linearGradient>
          <RevealMask id="aurR" w={w} h={h} p={reveal} />
          <filter id="aurRays" filterUnits="userSpaceOnUse" x={-120} y={-120} width={w + 240} height={h + 240}>
            <feTurbulence type="fractalNoise" baseFrequency="0.03 0.003" numOctaves={2} seed={11} />
            <feColorMatrix type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  2.6 0 0 0 -0.55" />
          </filter>
          <mask id="aurM" maskUnits="userSpaceOnUse" x={-60} y={-60} width={w + 120} height={h + 120}>
            <rect x={-100} y={-60} width={w + 200} height={h + 120} filter="url(#aurRays)"
              transform={`translate(${(d * 16).toFixed(2)} 0)`} />
          </mask>
          <Blur id="aurB1" s={3.5} w={w} h={h} />
          <Blur id="aurB2" s={22} w={w} h={h} />
          <Blur id="aurB3" s={0.8} w={w} h={h} />
        </defs>
        <g mask="url(#aurR)">
          {/* the halo, the far strand, the near strand's curtain of rays, then its bright wave edge */}
          <path d={poly(xs.map((px) => [px, edge1(px) + 46]))} fill="none" stroke="url(#aurG)" strokeWidth={100}
            opacity={0.5} filter="url(#aurB2)" />
          <g filter="url(#aurB1)">{curtain(edge2, 10, 5, 0.6, 'url(#aurG2)', 'b')}</g>
          <path d={line2} fill="none" stroke="url(#aurE)" strokeWidth={1.8} opacity={0.55} filter="url(#aurB3)" />
          <g mask="url(#aurM)"><g filter="url(#aurB1)">{curtain(edge1, 24, 5, 1, 'url(#aurG)', 'a')}</g></g>
          <path d={line1} fill="none" stroke="url(#aurE)" strokeWidth={3.4} opacity={1} filter="url(#aurB3)" />
        </g>
      </svg>
      <Grain id="aurN" w={w} h={h} amount={0.22} />
      <Words o={o} title={prog(tau, 0.8, 0.4)} line={prog(tau, 1.0, 0.4)} top={TEXT_TOP} />
    </Shell>
  );
};

// liquid: the cityscape's sunset (dusk blue, coral, amber, a pale gold) in slow blobs, blurred into one another, under
// a dark glass plate: the plate is opaque (G7: nothing of the screen behind it shows), the colour in it is the card's
// own, dimmed and blurred like frosted glass
type Blob = {c: string; x: number; y: number; r: number; ax: number; ay: number; vx: number; vy: number; p: number};
const LIQUID_BASE = '#1c2250';
const LIQUID: Blob[] = [
  {c: '#3355b0', x: 0.1, y: 0.2, r: 300, ax: 60, ay: 26, vx: 0.45, vy: 0.6, p: 0.0},     // dusk blue
  {c: '#2a2f86', x: 0.45, y: 0.95, r: 280, ax: 70, ay: 20, vx: 0.35, vy: 0.5, p: 1.3},   // deep dusk
  {c: '#f59a7a', x: 0.6, y: 0.05, r: 200, ax: 60, ay: 20, vx: 0.5, vy: 0.45, p: 5.1},    // peach
  {c: '#f2694f', x: 0.8, y: 0.95, r: 220, ax: 45, ay: 22, vx: 0.5, vy: 0.4, p: 2.2},     // coral
  {c: '#f7a335', x: 0.96, y: 0.42, r: 210, ax: 30, ay: 30, vx: 0.4, vy: 0.55, p: 3.1},   // amber
  {c: '#ffd796', x: 0.87, y: -0.05, r: 160, ax: 30, ay: 20, vx: 0.55, vy: 0.45, p: 4.0}, // pale gold
];
const PLATE_INSET = 14, PLATE_RIGHT = 640;     // the plate's right edge: the colour pools beyond it
const Blobs: React.FC<{w: number; h: number; d: number; bloom: (i: number) => number; dx?: number; dy?: number;
  blur: number}> = ({w, h, d, bloom, dx = 0, dy = 0, blur}) => (
  <div style={{position: 'absolute', left: -60, top: -60, width: w + 120, height: h + 120, background: LIQUID_BASE,
    filter: `blur(${blur}px)`}}>
    {LIQUID.map((b, i) => {
      const r = b.r * (0.35 + 0.65 * bloom(i));
      const cx = b.x * w + b.ax * Math.sin(b.vx * d + b.p) + 60 + dx, cy = b.y * h + b.ay * Math.cos(b.vy * d + 1.3 * b.p) + 60 + dy;
      return (
        <div key={i} style={{position: 'absolute', left: cx - r, top: cy - r, width: 2 * r, height: 2 * r,
          borderRadius: '50%', opacity: Math.min(1, 0.2 + bloom(i)),
          background: `radial-gradient(circle, ${b.c} 0%, ${rgba(b.c, 0.75)} 30%, ${rgba(b.c, 0)} 70%)`}} />
      );
    })}
  </div>
);
const Liquid: React.FC<{o: OpeningCardLayer; tau: number}> = ({o, tau}) => {
  const {w, h} = o.box;
  const on = prog(tau, 0, 0.35);
  const bloom = (i: number) => prog(tau, 0.05 + 0.07 * i, 0.9);   // each blob swells from small, one after another
  const plate = prog(tau, 0.35, 0.45);
  const d = drift(tau, o);
  const pi = PLATE_INSET, pw = PLATE_RIGHT - pi, ph = h - 2 * pi;
  return (
    <Shell o={o} on={on} rim={rgba('#ffd08c', 0.4)}>
      <Blobs w={w} h={h} d={d} bloom={bloom} blur={14} />
      <Grain id="liqN" w={w} h={h} amount={0.25} />
      {/* the glass: opaque, the same colour dimmed and blurred inside it, a sheen at its top, a fine rim */}
      <div style={{position: 'absolute', left: pi, top: pi, width: pw, height: ph, borderRadius: 12, overflow: 'hidden',
        opacity: plate, transform: `translateY(${(1 - plate) * 8}px)`,
        boxShadow: '0 6px 18px rgba(0, 0, 0, 0.45)'}}>
        <div style={{position: 'absolute', inset: 0, background: '#10152b'}} />
        <div style={{position: 'absolute', inset: 0, opacity: 0.22}}>
          <Blobs w={w} h={h} d={d} bloom={bloom} dx={-pi} dy={-pi} blur={30} />
        </div>
        <div style={{position: 'absolute', inset: 0,
          background: 'linear-gradient(172deg, rgba(255, 255, 255, 0.07) 0%, rgba(255, 255, 255, 0) 38%)'}} />
        <div style={{position: 'absolute', inset: 0, borderRadius: 12,
          boxShadow: 'inset 0 0 0 1px rgba(255, 255, 255, 0.14), inset 0 1px 0 rgba(255, 255, 255, 0.22)'}} />
      </div>
      <Words o={o} title={prog(tau, 0.85, 0.4)} line={prog(tau, 1.05, 0.4)} left={pi + 26}
        top={pi + Math.round((ph - (Math.round(TITLE_PX * 1.15) + 10 + Math.round(LINE_PX * 1.15))) / 2)}
        ink={{title: '#ffd49a', line: '#f8f6f3'}} />
    </Shell>
  );
};

// tide: night-sea layers (cobalt, ocean blue, teal, a sea green) rising through the card's foot, each see-through over
// the one behind, their swell settling like a signal; higher at the right, clear of the words; the front crest
// carries data points
type Layer = {fill: string; crest: string; level: number; lift: number; amp: number; l1: number; l2: number;
  v1: number; v2: number; p: number; a: number};
const TIDE: Layer[] = [
  {fill: '#1c3a78', crest: '#5d7fd0', level: 182, lift: 104, amp: 5, l1: 360, l2: 190, v1: 0.7, v2: 0.45, p: 0.0, a: 0.8},
  {fill: '#1d5a92', crest: '#63a8e0', level: 195, lift: 90, amp: 6, l1: 300, l2: 170, v1: 0.9, v2: 0.5, p: 1.7, a: 0.72},
  {fill: '#17808f', crest: '#72d0d6', level: 207, lift: 74, amp: 7, l1: 260, l2: 150, v1: 1.1, v2: 0.6, p: 3.1, a: 0.72},
  {fill: '#24a096', crest: '#d2f5ee', level: 218, lift: 56, amp: 7, l1: 230, l2: 130, v1: 1.3, v2: 0.7, p: 4.4, a: 0.82},
];
const Tide: React.FC<{o: OpeningCardLayer; tau: number}> = ({o, tau}) => {
  const {w, h} = o.box;
  const on = prog(tau, 0, 0.35);
  const calm = prog(tau, 0.3, 1.3);
  const d = drift(tau, o);
  const xs = across(w);
  return (
    <Shell o={o} on={on} rim={rgba('#72d0d6', 0.35)}>
      <div style={{position: 'absolute', inset: 0, background: 'linear-gradient(180deg, #0a1322 0%, #0d1a33 100%)'}} />
      <svg width={w} height={h} style={{position: 'absolute', left: 0, top: 0}}>
        <defs>
          {TIDE.map((l, i) => (
            <linearGradient key={i} id={`tideF${i}`} x1={0} y1={0} x2={0} y2={1}>
              <stop offset={0} stopColor={l.fill} stopOpacity={l.a} />
              <stop offset={1} stopColor={l.fill} stopOpacity={l.a * 0.55} />
            </linearGradient>
          ))}
          <Blur id="tideB" s={2.2} w={w} h={h} />
        </defs>
        {TIDE.map((l, i) => {
          const rise = prog(tau, 0.1 + 0.1 * i, 0.9);
          const amp = l.amp * (1 + 2.2 * (1 - calm));
          const top = (px: number) => l.level - l.lift * smooth(0.64, 1.0, px / w) + (1 - rise) * (h - l.level + l.lift + 40) +
            wave(px, d, amp, l.l1, l.l2, l.v1, l.v2, l.p);
          const pts = xs.map((px) => [px, top(px)] as [number, number]);
          const front = i === TIDE.length - 1;
          return (
            <g key={i}>
              <path d={`${poly(pts)} L ${w + 30} ${h + 40} L -30 ${h + 40} Z`} fill={`url(#tideF${i})`} />
              <path d={poly(pts)} fill="none" stroke={l.crest} strokeWidth={front ? 5 : 3} opacity={0.5} filter="url(#tideB)" />
              <path d={poly(pts)} fill="none" stroke={l.crest} strokeWidth={front ? 2.2 : 1.6} opacity={front ? 0.95 : 0.7} />
              {front ? Array.from({length: Math.floor(w / 41)}, (_, k) => {
                const px = 20 + k * 41;
                return <circle key={k} cx={px} cy={top(px)} r={4} fill="#eafcf8" opacity={0.95 * rise} />;
              }) : null}
            </g>
          );
        })}
      </svg>
      <Grain id="tideN" w={w} h={h} amount={0.2} />
      <Words o={o} title={prog(tau, 0.85, 0.4)} line={prog(tau, 1.05, 0.4)} top={TEXT_TOP} />
    </Shell>
  );
};

// sheen: a deep brown card (the brand's panel brown, warming to copper at the right) that a slanted, wave-shaped fold
// of light glides across, gold in its glow and nearly white at its core, coming to rest near the right edge; the
// copper warms in behind the light as it passes
const Sheen: React.FC<{o: OpeningCardLayer; tau: number}> = ({o, tau}) => {
  const {w, h} = o.box;
  const on = prog(tau, 0, 0.35);
  const glide = prog(tau, 0.1, 1.25);
  const d = drift(tau, o);
  const xc = -160 + (w * 0.84 + 160) * glide;
  // the fold's centre at height py: slanted (its top further right), one slow S along it that drifts
  const fold = (py: number, off: number, k: number) => xc + off - 0.35 * (py - h / 2) +
    k * 16 * Math.sin((TWO_PI * py) / (1.6 * h) + 0.6 * d + off * 0.02);
  const ys: number[] = [];
  for (let py = -40; py <= h + 40; py += 5) {
    ys.push(py);
  }
  const path = (off: number, k: number) => poly(ys.map((py) => [fold(py, off, k), py]));
  return (
    <Shell o={o} on={on} rim={rgba('#e4c493', 0.4)}>
      <div style={{position: 'absolute', inset: 0, background: '#170a04'}} />
      <div style={{position: 'absolute', inset: 0, opacity: glide,
        background: 'linear-gradient(100deg, #170a04 0%, #2a1409 45%, #45230f 66%, #7a4220 86%, #9a582b 100%)'}} />
      <svg width={w} height={h} style={{position: 'absolute', left: 0, top: 0, mixBlendMode: 'screen'}}>
        <defs>
          <linearGradient id="shG" x1={0} y1={0} x2={0} y2={1}>
            <stop offset={0} stopColor="#f3dcae" />
            <stop offset={0.6} stopColor="#e4c493" />
            <stop offset={1} stopColor="#c07a35" />
          </linearGradient>
          <Blur id="shB1" s={34} w={w} h={h} />
          <Blur id="shB2" s={11} w={w} h={h} />
          <Blur id="shB3" s={1.5} w={w} h={h} />
        </defs>
        {/* the broad satin glow, the second fold behind, the fold's body, then its bright core */}
        <path d={path(0, 1)} fill="none" stroke="url(#shG)" strokeWidth={150} opacity={0.38} filter="url(#shB1)" />
        <path d={path(62, 0.8)} fill="none" stroke="url(#shG)" strokeWidth={22} opacity={0.3} filter="url(#shB2)" />
        <path d={path(62, 0.8)} fill="none" stroke="#fbe6c0" strokeWidth={2.2} opacity={0.4} filter="url(#shB3)" />
        <path d={path(0, 1)} fill="none" stroke="url(#shG)" strokeWidth={40} opacity={0.55} filter="url(#shB2)" />
        <path d={path(0, 1)} fill="none" stroke="#fff4dc" strokeWidth={4} opacity={0.85} filter="url(#shB3)" />
      </svg>
      <Grain id="shN" w={w} h={h} amount={0.2} />
      <Words o={o} title={prog(tau, 1.0, 0.4)} line={prog(tau, 1.1, 0.4)} top={TEXT_TOP} />
    </Shell>
  );
};

export const OpeningCard: React.FC<{o: OpeningCardLayer}> = ({o}) => {
  const frame = useCurrentFrame();
  const {fps, width} = useVideoConfig();
  const t = frame / fps;
  // an unknown or missing variant fails the render on every frame (Fable, 2026-10-27: it fell back to Journey, the
  // dropped design, and only the final's own series layer would have shown it)
  if (!OPENING_VARIANTS.includes(o.variant)) {
    throw new Error(`OpeningCard: no variant ${JSON.stringify(o.variant)} (one of ${OPENING_VARIANTS.join(', ')})`);
  }
  const tau = Math.min(t - o.t0, o.t1 - t);
  if (tau <= 0) {
    return null;
  }
  if (o.variant === 'copperTide') {
    return <CopperTideCard o={o} />;
  }
  if (o.variant === 'pipe') {
    return <Pipe o={o} tau={tau} frameW={width} />;
  }
  if (o.variant === 'tiles') {
    return <Tiles o={o} tau={tau} />;
  }
  if (o.variant === 'aurora') {
    return <Aurora o={o} tau={tau} />;
  }
  if (o.variant === 'liquid') {
    return <Liquid o={o} tau={tau} />;
  }
  if (o.variant === 'tide') {
    return <Tide o={o} tau={tau} />;
  }
  if (o.variant === 'sheen') {
    return <Sheen o={o} tau={tau} />;
  }
  if (o.variant === 'journey') {
    return <Journey o={o} tau={tau} />;
  }
  throw new Error(`OpeningCard: no drawing for variant ${JSON.stringify(o.variant)}`);
};

// Samples over S3's opening (the series card's box and span, cta.json series)
export const OPENING_CARD_SAMPLE: OpeningCardProps = {durationInFrames: 180, fps: 30, width: 1920, height: 1080,
  layer: {t0: 0.0, t1: 5.78, title: 'Amazon Quick Series', lines: ['QS Journey 1: S3 Union'],
    box: {x: 1004, y: 640, w: 821, h: 230}, variant: 'pipe'}};
// Round 3's pick (the CopperTide composition in Root.tsx)
export const COPPER_TIDE_SAMPLE: OpeningCardProps = {...OPENING_CARD_SAMPLE,
  layer: {...OPENING_CARD_SAMPLE.layer, variant: 'copperTide'}};

export const OpeningCardPreview: React.FC<OpeningCardProps> = ({still, layer}) => (
  <AbsoluteFill>
    {still ? <Img src={staticFile(still)} /> : null}
    <OpeningCard o={layer} />
  </AbsoluteFill>
);
