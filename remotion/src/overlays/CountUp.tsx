import React from 'react';
import {Box, Edge, exitLeft, FONT, look, MOTION, Panel, Placed, PreviewProps, PreviewStage, prog, SIZE, useEditTime,
  Variant, lh} from './kit';

// CountUp (David's pick, 2026-10-27: "Numbers that count up as they're said"): a number the narration says, rolling
// up from 0 on its word the way remocn's rolling number does (each digit a column that turns; a higher place fades in
// and rises as the count reaches it), on the house panel. The digits are drawn here, after remocn's
// vendor/remocn/rolling-number (MIT), not by it: that component times its count and its reveal on curves of its own
// (an ease-out and a sine) and asks for weight 800, where every overlay moves on the house curve (G19, R131: kit's
// prog) and Courier New's stand-in has no ExtraBold to give (Fable, R108, 2026-10-27). Three lines, each
// its own font and colour (G10, G11) and none sharing a line, so no capital heights to match (G12):
//   value   the number, Courier New bold (data, R143) in the heading colour, counting from `from` (0) over count_s
//   unit    what it counts ("rows", "cancellations"), heading type in the body colour, with the panel
//   detail  optional, in the muted colour: with the panel, or on its own word (detail_at, R80); its room is kept from
//           the start, so the panel never changes size (G17)
// arrange "row" puts the number left of the two lines instead, for a short band (Athena's, above its chart): the
// digits then span the lines exactly, their tops on the first line's capital height and their feet on the second
// line's baseline (G12, measured on Courier New Bold and Segoe UI: digits 0.66 em tall, the digit top 0.16 em into
// the digit's 1.1 em cell; Segoe's capitals 0.70 em, its baseline 55 px into a 64 px line at 56 px), seen
// through a window just taller than the digits, so the turning digits pass through it like an odometer's.
// Only a number the line says and the screen or the data confirms (the exercise's FACT_CHECK.md). The panel comes in
// with the term chip's 0.3 s fade and 20 px rise on the number's word (t0) and the count starts with it; exit_s
// (default 0.3 s) out. Variant (R140); placement a box in frame px (the panel is centred in it) or an edge of
// title-safe (default: top).

export type CountUpLayer = {id: string; step?: string; layout: 'count_up'; t0: number; t1: number; variant: Variant;
  value: number; from?: number; unit: string; detail?: string; detail_at?: number; count_s?: number; exit_s?: number;
  arrange?: 'stack' | 'row'; box?: Box; edge?: Edge};

const NUMBER_PX = 128;          // the number (Courier New: a 0.42 em x-height, so data text runs large, R161)
const COUNT_S = 1.0;            // the count's length: it lands about as the number is said
const CELL_EM = 0.62;           // a digit column's width (the rolling number's own)
const GROUP_EM = 0.34;          // its thousands gap
// "row": two 56 px lines in 64 px, the number sized so its digits run from line 1's capital top to line 2's baseline
const ROW_LINE = 64;
const ROW_CAP_TOP = 16.0;                                  // Segoe UI at 56 px: capital top in its 64 px line
const ROW_SPAN = ROW_LINE + 0.70 * SIZE.body;              // line 1's capital top to line 2's baseline (103.2 px)
const DIGIT_EM = 0.6626;                                   // Courier New Bold digits, round overshoot included
const DIGIT_TOP_EM = 0.1632;                               // their top below the rolling number's cell top
const ROW_NUMBER_PX = Math.round(ROW_SPAN / DIGIT_EM);     // 156 (measured on AT19's render: within 1 px)
const WINDOW_PX = 10;                                      // the window's room above and below the digits

const REVEAL_BAND = 0.4;        // a place fades in as the count goes from 40% to 100% of its first value (10, 100, ...)
const REVEAL_RISE_EM = 0.32;    // and rises this far as it does

const digitsWide = (n: number) => {
  const d = String(Math.max(0, Math.round(Math.abs(n)))).length;
  return d * CELL_EM + Math.floor((d - 1) / 3) * GROUP_EM;
};

// How far a place's column turns between two values (whole turns of ten, then the step to the last digit)
const placeTravel = (start: number, end: number, place: number) => {
  const pow = 10 ** place;
  const up = end >= start;
  const steps = up ? (Math.floor(end / pow) % 10 - Math.floor(start / pow) % 10 + 10) % 10
    : (Math.floor(start / pow) % 10 - Math.floor(end / pow) % 10 + 10) % 10;
  const magnitude = Math.floor(Math.abs(end - start) / (pow * 10)) * 10 + steps;
  return up ? magnitude : -magnitude;
};
const wrap10 = (v: number) => ((v % 10) + 10) % 10;

// The number at progress e (0..1, the house curve's), centred in its parent: one clipped column per place, each a
// strip 0..9,0 moved up by its digit, the higher places revealed on the house curve as the count reaches them
const Digits: React.FC<{from: number; to: number; e: number; px: number; colour: string}> = ({from, to, e, px, colour}) => {
  const cell = px * 1.1;
  const current = from + e * (to - from);
  const digits = String(Math.max(from, to)).length;
  const cells: React.ReactNode[] = [];
  for (let place = 0; place < digits; place++) {
    if (place > 0 && place % 3 === 0) {
      cells.unshift(<span key={`s${place}`} style={{display: 'inline-block', width: `${GROUP_EM}em`, height: cell}} />);
    }
    const pow = 10 ** place;
    const reveal = place === 0 ? 1 : prog(current, pow * REVEAL_BAND, pow * (1 - REVEAL_BAND));
    const value = wrap10(Math.floor(from / pow) % 10 + e * placeTravel(from, to, place));
    cells.unshift(
      <span key={`d${place}`} style={{display: 'inline-block', overflow: 'hidden', height: cell, width: `${CELL_EM}em`,
        verticalAlign: 'top', textAlign: 'center', opacity: reveal,
        transform: `translateY(${(1 - reveal) * px * REVEAL_RISE_EM}px)`}}>
        <span style={{display: 'flex', flexDirection: 'column', transform: `translateY(${-value * cell}px)`}}>
          {[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 0].map((d, i) => (
            <span key={i} style={{height: cell, lineHeight: `${cell}px`}}>{d}</span>
          ))}
        </span>
      </span>,
    );
  }
  return (
    <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
      <div style={{display: 'flex', alignItems: 'flex-start', ...FONT.data, fontSize: px, color: colour,
        fontVariantNumeric: 'tabular-nums', letterSpacing: '-0.03em', lineHeight: 1}}>{cells}</div>
    </div>
  );
};

export const CountUp: React.FC<{o: CountUpLayer}> = ({o}) => {
  const {t, fps} = useEditTime(o.t0);
  const L = look(o.variant);
  const {inS, risePx} = MOTION.composition.termChip;
  const p = prog(t, o.t0, inS);
  const out = exitLeft(t, o.t1, o.exit_s ?? 0.3, fps);
  const detail = o.detail_at !== undefined && o.detail_at > o.t0 ? prog(t, o.detail_at, inS) : 1;
  // the count on the house curve from its word, landed count_s later (pipeline/edit/checks.py COUNT_S: R185's
  // reading time runs from there)
  const e = prog(t, o.t0, o.count_s ?? COUNT_S);
  const from = Math.max(0, Math.round(o.from ?? 0));
  const to = Math.max(0, Math.round(o.value));
  const number = (px: number) => <Digits from={from} to={to} e={e} px={px} colour={L.heading} />;
  if (o.arrange === 'row') {
    const w = Math.ceil(digitsWide(Math.max(from, to)) * ROW_NUMBER_PX) + 8;
    return (
      <Placed box={o.box} edge={o.edge} fallback="top">
        <div style={{opacity: p * out, transform: `translateY(${(1 - p) * risePx}px)`}}>
          <Panel variant={o.variant} style={{display: 'flex', alignItems: 'flex-start', gap: 28, padding: '14px 44px 14px 36px'}}>
            <div style={{position: 'relative', width: w, height: ROW_LINE * 2, flex: 'none'}}>
              <div style={{position: 'absolute', left: 0, right: 0, top: ROW_CAP_TOP - WINDOW_PX,
                height: ROW_SPAN + WINDOW_PX * 2, overflow: 'hidden'}}>
                <div style={{position: 'absolute', left: 0, right: 0, top: WINDOW_PX - DIGIT_TOP_EM * ROW_NUMBER_PX,
                  height: Math.round(ROW_NUMBER_PX * 1.1)}}>{number(ROW_NUMBER_PX)}</div>
              </div>
            </div>
            <div>
              <div style={{...FONT.heading, fontSize: SIZE.body, lineHeight: `${ROW_LINE}px`, color: L.body,
                whiteSpace: 'nowrap'}}>{o.unit}</div>
              <div style={{...FONT.body, fontSize: SIZE.body, lineHeight: `${ROW_LINE}px`, color: L.muted,
                whiteSpace: 'nowrap', opacity: o.detail ? detail : 0}}>{o.detail ?? ''}</div>
            </div>
          </Panel>
        </div>
      </Placed>
    );
  }
  return (
    <Placed box={o.box} edge={o.edge} fallback="top">
      <div style={{opacity: p * out, transform: `translateY(${(1 - p) * risePx}px)`}}>
        <Panel variant={o.variant} style={{display: 'flex', flexDirection: 'column', alignItems: 'center',
          padding: '22px 44px 26px'}}>
          <div style={{position: 'relative', width: Math.ceil(digitsWide(Math.max(from, to)) * NUMBER_PX) + 8,
            height: Math.round(NUMBER_PX * 1.1)}}>
            {number(NUMBER_PX)}
          </div>
          <div style={{...FONT.heading, fontSize: SIZE.heading, lineHeight: lh(SIZE.heading), color: L.body,
            whiteSpace: 'nowrap'}}>{o.unit}</div>
          {o.detail ? (
            <div style={{...FONT.body, fontSize: SIZE.body, lineHeight: lh(SIZE.body), color: L.muted,
              whiteSpace: 'nowrap', opacity: detail}}>{o.detail}</div>
          ) : null}
        </Panel>
      </div>
    </Placed>
  );
};

export type CountUpProps = PreviewProps<CountUpLayer>;

// S3's "56 rows" (p2.11): the count on "56 rows", what the 56 are on "28 February days"
export const COUNT_UP_SAMPLE: CountUpProps = {durationInFrames: 150, fps: 30, width: 1920, height: 1080, still: '',
  layer: {id: 'count-rows', layout: 'count_up', t0: 0.5, t1: 4.6, variant: 'dark', value: 56, unit: 'rows',
    detail: '28 days × 2 airports', detail_at: 1.9, count_s: 0.9, box: {x: 1020, y: 150, w: 680, h: 360}}};

export const CountUpPreview: React.FC<CountUpProps> = ({still, layer}) => (
  <PreviewStage still={still} t0={layer.t0} t1={layer.t1}><CountUp o={layer} /></PreviewStage>
);
