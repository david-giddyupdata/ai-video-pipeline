import React, {useLayoutEffect, useRef} from 'react';
import {useCurrentFrame, useVideoConfig} from 'remotion';
import CTA from './data/cta.json';
import {Box} from './kit';

// Copper Tide (2026-10-27, David: "I like option 1. Copper Tide."): the series card David picked from Claude Desktop's
// options page, research/overlay_build/qs1bs3/series-card-options.html (option 1; its prompt is
// opening_cards_r1/PROMPT_for_Claude_Desktop.md). A port, not a redesign: the page's drawCopper, its helpers (lerp,
// ease, seg, rr, cycGrad, band, rot), its clock and its text placement, line for line, so the card here is the card
// David watched. Braided ribbons (brand copper, golds, teal) stream along the top edge while a deep-brown panel unrolls
// from the right on a soft wavy leading edge; the title in gold, the video's line in cream, both settling leftward.
//   * The clock: t is seconds from the layer's t0 (the page's t: the ribbons keep flowing forward through the exit, so
//     the exit is the entrance's shapes in reverse, not a reversed video). e is the page's entranceClock with its GONE
//     at t1: 0 -> E (1.48 s), held, then back to 0 ending at t1. The page has GONE 5.78 = the stage's span (cta.json
//     spanS), so on the stage this is the page's clock exactly; for any span it is min(t, E, span - t).
//   * The surface is a <canvas> drawn each frame from (t, e), a pure function of them (no randomness), with the page's
//     context attributes (willReadFrequently: Chrome's CPU canvas, as the page draws on). The text is DOM, as on the
//     page: the same font stacks, sizes, line-height 1, colours, place and motion, so Chrome lays it out the same.
//   * Text lands only once the panel under it is opaque (the panel is whole from e = 0.85; the title starts at 0.88).
// The design is drawn for the 821 x 230 box (cta.json series.box); the canvas takes the layer's box size. The card
// holds one line under the title (series_fit stops a second). `hideText` draws everything but the words (measuring
// what is right behind them, G6). Everything outside the card is transparent.
// The canvas is a 1:1 bitmap of the box (w x h px, as the page's): at a render --scale other than 1 the browser
// upsamples the ribbons while the DOM text stays crisp. The final and the 0.5 check stills are fine; a 2x render
// would want the bitmap at w * scale (and the blur radii with it).
// The title's weight is cta.json's series.designs.copperTide.titleWeight, the one copy, which series_fit measures in
// too: 700 draws Berlin Sans FB Bold, as the options page did ("Berlin Sans FB Demi" matches no font in Chrome, so its
// 700 fell to the Bold) and David approved; 600 would draw the Demi of R243 (David's answer pending).
// Its timing constants (COPPER_E, TEXT1's start) and COPPER_TEXT match that block (tests/test_series_choice.py).

export type CopperTideLayer = {t0: number; t1: number; title: string; lines: string[]; box: Box; hideText?: boolean;
  linePx?: number};   // linePx: a smaller line under the title for one video (pipeline.edit.cta LAYER_KEYS; 05-C C1)

// ---- timing: the page's, seconds from the card's own start ----
export const COPPER_E = 1.48;                    // entrance length; settled at 1.48 s
const TEXT1: [number, number] = [0.88, 1.30];    // on the entrance clock e: the title, then the line
const TEXT2: [number, number] = [1.02, 1.48];

const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);
const lerp = (a: number, b: number, u: number) => a + (b - a) * u;
const ease = (x: number) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);   // cubic in-out
const seg = (e: number, a: number, b: number) => ease(clamp01((e - a) / (b - a)));

// The page's entranceClock (0 -> E, hold, E -> 0 by GONE) with GONE = the span: identical to it for span >= 2E.
export const copperClock = (t: number, span: number) => (t <= 0 ? 0 : Math.max(0, Math.min(t, COPPER_E, span - t)));

// ---- drawing helpers (the page's) ----
type Ctx = CanvasRenderingContext2D;
const rr = (c: Ctx, x: number, y: number, w: number, h: number, r: number) => {
  c.beginPath();
  if (w <= 0 || h <= 0) {
    return;
  }
  r = Math.max(0, Math.min(r, w / 2, h / 2));
  c.moveTo(x + r, y);
  c.arcTo(x + w, y, x + w, y + h, r);
  c.arcTo(x + w, y + h, x, y + h, r);
  c.arcTo(x, y + h, x, y, r);
  c.arcTo(x, y, x + w, y, r);
  c.closePath();
};
// Horizontal gradient that repeats every `period` px and scrolls by `shift` px, seamlessly.
const cycGrad = (c: Ctx, colors: string[], shift: number, period: number) => {
  const off = ((shift % period) + period) % period;
  const g = c.createLinearGradient(-off, 0, -off + 2 * period, 0);
  const n = colors.length;
  for (let k = 0; k <= 2 * n; k++) {
    g.addColorStop(k / (2 * n), colors[k % n]);
  }
  return g;
};
// Filled band between yc(x) - th(x) and yc(x) + th(x).
const band = (c: Ctx, x0: number, x1: number, yc: (x: number) => number, th: (x: number) => number, step = 5) => {
  c.beginPath();
  for (let x = x0; x <= x1; x += step) {
    c.lineTo(x, yc(x) - th(x));
  }
  for (let x = x1; x >= x0; x -= step) {
    c.lineTo(x, yc(x) + th(x));
  }
  c.closePath();
};
const rot = <T,>(a: T[], i: number) => a.map((_, k) => a[(k + i) % a.length]);

const RIBBONS = ['#7b4622', '#d0b68b', '#e4c493', '#335964'];   // brand copper, golds, teal

// The page's drawCopper(c, t, e), its W and H the box's.
export const drawCopper = (c: Ctx, W: number, H: number, t: number, e: number) => {
  const s = seg(e, 0, 0.85);
  if (s <= 0) {
    return;
  }
  c.save();
  rr(c, 0, 0, W, H, 16);
  c.clip();
  // panel unrolls from the right on a soft wavy leading edge
  const xL = lerp(W + 40, -40, s);
  c.beginPath();
  c.moveTo(W + 2, -2);
  c.lineTo(W + 2, H + 2);
  for (let y = H + 2; y >= -2; y -= 5) {
    c.lineTo(xL + 24 * Math.sin(y * 0.03 + t * 1.1), y);
  }
  c.closePath();
  c.clip();

  let g = c.createLinearGradient(W, 0, 0, H);
  g.addColorStop(0, '#432613');
  g.addColorStop(0.45, '#28160b');
  g.addColorStop(1, '#1a0e06');
  c.fillStyle = g;
  c.fillRect(0, 0, W, H);
  const rg = c.createRadialGradient(W, -30, 0, W, -30, 240);
  rg.addColorStop(0, 'rgba(123,70,34,.45)');
  rg.addColorStop(1, 'rgba(123,70,34,0)');
  c.fillStyle = rg;
  c.fillRect(0, 0, W, H);
  // shade under the ribbons for depth
  g = c.createLinearGradient(0, 40, 0, 72);
  g.addColorStop(0, 'rgba(0,0,0,.28)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  c.fillStyle = g;
  c.fillRect(0, 40, W, 32);

  const flow = (1 - s) * 2.2;
  c.globalCompositeOperation = 'lighter';
  for (let pass = 0; pass < 2; pass++) {
    c.filter = pass === 0 ? 'blur(7px)' : 'none';
    for (let i = 0; i < 4; i++) {
      const ph = t * (0.5 + 0.11 * i) + i * 1.3 + flow;
      const yc = (x: number) => 16 + i * 6 + 9 * Math.sin(x * 0.0085 + ph) + 4 * Math.sin(x * 0.021 - t * 0.4 + i);
      const th = (x: number) => 3 + 2.6 * (0.5 + 0.5 * Math.sin(x * 0.013 + t * 0.3 + i * 2));
      band(c, -10, W + 10, yc, th);
      c.fillStyle = cycGrad(c, rot(RIBBONS, i), t * 28 + i * 90, W);
      c.globalAlpha = pass === 0 ? 0.35 : 0.6;
      c.fill();
    }
  }
  c.restore();
};

// ---- the text: the page's OPTIONS[0].text and .anim ----
export const COPPER_TEXT = {left: 40, t1: 70, t2: 146, c1: '#e4c493', c2: '#f6efe4', zoneRight: 790};
const LINE_STEP = 56;              // a second line's offset (the box has room for one: series_fit stops a second)
const L1: React.CSSProperties = {fontFamily: '"Berlin Sans FB Demi", "Berlin Sans FB", "Trebuchet MS", "Segoe UI", sans-serif',
  fontWeight: CTA.series.designs.copperTide.titleWeight, fontSize: 64};
const L2: React.CSSProperties = {fontFamily: '"Segoe UI", "Segoe UI Variable Text", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif',
  fontWeight: 400, fontSize: 56};
const L2_PX = 56;                   // the line's size; a layer's linePx sets a smaller one, centred on the same band
const anim = (p: number) => ({o: p, x: (1 - p) * 16, y: 0, s: 1, ls: 0});
const lineStyle = (st: ReturnType<typeof anim>, left: number, top: number): React.CSSProperties => ({
  position: 'absolute', left, top, whiteSpace: 'nowrap', lineHeight: 1, transformOrigin: '0 50%',
  opacity: st.o, transform: `translate(${st.x}px, ${st.y}px) scale(${st.s})`, letterSpacing: `${st.ls}em`,
});

export const CopperTideCard: React.FC<{o: CopperTideLayer}> = ({o}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps - o.t0;                  // the page's t
  const e = copperClock(t, o.t1 - o.t0);
  const {x, y, w, h} = o.box;
  const ref = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => {
    const cv = ref.current;
    const c = cv ? cv.getContext('2d', {willReadFrequently: true}) : null;
    if (!c) {
      return;
    }
    c.clearRect(0, 0, w, h);
    c.save();
    drawCopper(c, w, h, t, e);
    c.restore();
  }, [w, h, t, e]);
  if (e <= 0) {
    return null;
  }
  const s1 = anim(seg(e, TEXT1[0], TEXT1[1])), s2 = anim(seg(e, TEXT2[0], TEXT2[1]));
  const T = COPPER_TEXT;
  return (
    <div style={{position: 'absolute', left: x, top: y, width: w, height: h}}>
      <canvas ref={ref} width={w} height={h} style={{position: 'absolute', left: 0, top: 0, width: w, height: h}} />
      {o.hideText ? null : (
        <>
          <div style={{...lineStyle(s1, T.left, T.t1), ...L1, color: T.c1}}>{o.title}</div>
          {o.lines.map((l, i) => (
            <div key={i} style={{...lineStyle(s2, T.left, T.t2 + i * LINE_STEP + (L2_PX - (o.linePx ?? L2_PX)) / 2),
              ...L2, fontSize: o.linePx ?? L2_PX, color: T.c2}}>{l}</div>
          ))}
        </>
      )}
    </div>
  );
};
