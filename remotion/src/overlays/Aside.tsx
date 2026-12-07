import React from 'react';
import {AbsoluteFill, Img, OffthreadVideo, Sequence, staticFile, useVideoConfig} from 'remotion';
import {Box, Edge, exitLeft, FONT, LAYOUT, look, MOTION, Panel, Placed, PreviewProps, PreviewStage, prog, rgba, SIZE,
  TOKENS, useEditTime, Variant, lh} from './kit';
import {PieceItem} from './pieces';
import artTable from './data/aside_art.json';

// Aside (the overlay plan's composition 5; David's drop-in asides of ep03: the brain in an oval vignette at 2:23, the
// piggy bank popping over its disc at 6:14): an attention grabber (R138) that drops in on its noun. Two kinds:
//   art    a PNG with alpha in the public dir (o.art.main). An oval plate in the panel's colour (R140: dark on a light
//          screen) grows on the word, and the art pops over it with the asides' pop (MOTION.pop: 0.76 s to a peak
//          of 1.1 and back, the one place R131 allows overshoot; done with prog, not spring), holds, and leaves with
//          a fade and a small shrink (0.5 s). The art is drawn at its content's size: data/aside_art.json holds each
//          file's opaque box (or o.art.content / o.art.size give it), so wide transparent margins don't shrink it.
//   video  an .mp4 in the public dir (o.video.main), shown inside a soft oval vignette or a rounded panel, so nothing
//          needs keying (R150's Abacus clips: first frame on the panel's colour). It starts on the word, muted, and
//          the whole frame pops. Untested: no clip exists yet.
// o.frame picks the frame: 'oval' (the default), 'panel' (the house rounded panel), 'none' (the art alone, with the
// panel's shadow) or 'card' (R320, R331: the art unmodified on a cream card filling o.box, a plain fade and a uniform
// scale in and out, no pop: for a mark whose owner allows nothing else, the official PostgreSQL logo; it fills o.box
// exactly, so the height floor below and the label don't apply). o.dim (R368, card only): the screen behind dimmed, as
// the highlighter dims (tokens color.dim at dimOpacity, fading with the card), for a picture of a screen shown in the
// screen's place; a picture inside a dark panel leaves the screen as it is. A card's items may carry a `mark` (R376: an
// arrow or a box on the picture, in frame px), drawn from the item's word in the edit's drawn-mark look and held to its
// until, else to the card's exit, moving with the card. An optional label (FONT.heading) sits in a chip tucked under the plate, on label_at (by default as
// the pop settles). Height: o.height in frame px, kept to 25 to 40% of the frame (34% by default), and inside o.box
// when one is given. Placement: a box in frame px or an edge of title-safe (right by default).

export type AsideFrame = 'oval' | 'panel' | 'none' | 'card';
export type AsideArt = {main: string; content?: Box; size?: {w: number; h: number}};
export type AsideVideo = {main: string; from?: number; aspect?: number};
export type AsideLayer = {id: string; step?: string; layout: 'aside'; t0: number; t1: number; variant: Variant;
  items: PieceItem[]; art?: AsideArt; video?: AsideVideo; frame?: AsideFrame; label?: string; label_at?: number;
  height?: number; box?: Box; edge?: Edge; dim?: boolean; insets?: AsideInset[]; mark_stroke?: number};

const KNOWN = artTable.art as Record<string, {w: number; h: number; content: Box}>;
const OVAL = {w: 1.18, h: 1.3};    // the oval plate around the art's content box
const PANEL_PAD = 0.12;            // the rounded panel's padding, a share of the art's height
const FROM = 0.3;                  // the pop starts at 30% of the size
const LABEL_H = 84;                // the label chip (60 px heading type, R161)
const LABEL_TUCK = 22;             // how far the chip tucks under the plate's lower edge
const OUT_SCALE = 0.92;            // the shrink as it fades out (the piggy bank's shrink)
const DEFAULT_H = 0.34;            // of the frame's height
const MAX_W = 0.4;                 // of title-safe's width, when no box is given
const CARD_PAD = 12;               // the card's room round the art
const CARD_IN_S = 0.5;             // the card's fade and scale
const CARD_FROM = 0.85;            // its scale at the start
const CARD_BORDER = 2;             // the card's border: its children sit inside it
// R376: marks on a card's picture look like the edit's drawn marks at the 2.2x rest (Marks.tsx, style draw: a 5 px stroke,
// 22 px head and 3 px corners in source px), drawn in 0.8 s from tail to tip or corner to corner, faded in 0.25 s
const MARK = {stroke: 11, head: 48, corner: 7, drawS: 0.8, outS: 0.25};

// R522: the wide stroke (MARK.stroke) belongs only on a magnified inset; a mark on the picture of a screen takes the
// normal one, the edit's drawn stroke in source px (Marks.tsx: 5 px). A mark's own `stroke`, else the layer's
// mark_stroke, else MARK.stroke as before; the head and corners scale with it.
export const NORMAL_STROKE = 5;
export type CardMark = {kind: 'arrow' | 'rect'; from: [number, number]; to: [number, number]; stroke?: number};
type MarkedItem = PieceItem & {mark?: CardMark};

const CardMarkShape: React.FC<{m: CardMark; t: number; at: number; until?: number; stroke?: number}> = (
  {m, t, at, until, stroke}) => {
  if (t < at) return null;
  const e = prog(t, at, MARK.drawS);
  const seen = until === undefined ? 1 : 1 - prog(t, until, MARK.outS);
  if (seen <= 0) return null;
  const sw = m.stroke ?? stroke ?? MARK.stroke;
  const k = sw / MARK.stroke;
  const [ax, ay] = m.from;
  const bx = ax + (m.to[0] - ax) * e, by = ay + (m.to[1] - ay) * e;
  const c = TOKENS.color.accent;
  if (m.kind === 'rect') {
    return <rect x={Math.min(ax, bx)} y={Math.min(ay, by)} width={Math.abs(bx - ax)} height={Math.abs(by - ay)}
      rx={MARK.corner * k} ry={MARK.corner * k} fill="none" stroke={c} strokeWidth={sw} strokeLinejoin="round" opacity={seen} />;
  }
  const len = Math.hypot(bx - ax, by - ay);
  if (len < 1) return null;
  const ux = (bx - ax) / len, uy = (by - ay) / len;
  const hl = Math.min(MARK.head * k, len * 0.5), hw = hl * 0.6;              // an open chevron, as the drawn arrows
  const base = {x: bx - ux * hl, y: by - uy * hl};
  return (
    <g stroke={c} strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" fill="none" opacity={seen}>
      <line x1={ax} y1={ay} x2={bx} y2={by} />
      <polyline points={`${base.x - uy * hw},${base.y + ux * hw} ${bx},${by} ${base.x + uy * hw},${base.y - ux * hw}`} />
    </g>
  );
};

// R527, G35 (2026-11-07): a magnified inset on a card's picture. It fades in on its item's word (`item`: an item key;
// its `until`, if any, fades it out, else the card's exit does) and shows `crop` (art px, [x0, y0, x1, y1]) of the
// same art, magnified to fit `box` (frame px; the crop's shape is kept, centred in the box), with a thin house rule
// round it. `mark` (art px) is the spot it is about: a box drawn on the inset (stroke_inset, the wide stroke by
// default) and, at the same moment, on the picture's same spot (stroke_spot, the normal stroke by default), both in
// the drawn-mark look, from `mark_item`'s word (default: as the inset's fade ends) to that item's until, else the
// inset's. Needs the art's size (o.art.size, or its row in data/aside_art.json) to map art px to the frame.
export type AsideInset = {item: string; crop: [number, number, number, number]; box: Box;
  mark?: [number, number, number, number]; mark_item?: string; stroke_inset?: number; stroke_spot?: number};
const INSET_IN_S = 0.4;            // its fade in (and out)
const INSET_RULE = 2;              // its border (LAYOUT.panel.ruleWidthPx)

// Where the art is drawn in a card (objectFit contain inside the border and padding), frame px, and its scale.
export const cardArtRect = (box: Box, size: {w: number; h: number}) => {
  const inner = CARD_BORDER + CARD_PAD;
  const cw = box.w - 2 * inner, ch = box.h - 2 * inner;
  const s = Math.min(cw / size.w, ch / size.h);
  return {x: box.x + inner + (cw - size.w * s) / 2, y: box.y + inner + (ch - size.h * s) / 2, s};
};

// The inset's own rect inside its box (the crop's shape, centred) and its magnification of art px.
export const insetRect = (ins: AsideInset) => {
  const [x0, y0, x1, y1] = ins.crop;
  const k = Math.min(ins.box.w / (x1 - x0), ins.box.h / (y1 - y0));
  const w = (x1 - x0) * k, h = (y1 - y0) * k;
  return {x: ins.box.x + (ins.box.w - w) / 2, y: ins.box.y + (ins.box.h - h) / 2, w, h, k};
};

const CardInset: React.FC<{o: AsideLayer; ins: AsideInset; size: {w: number; h: number}; src: string; t: number;
  origin: {x: number; y: number}}> = ({o, ins, size, src, t, origin}) => {
  const it = o.items.find((i) => i.key === ins.item);
  if (!it) throw new Error(`aside ${o.id}: inset item '${ins.item}' is not among its items`);
  const mi = ins.mark_item ? o.items.find((i) => i.key === ins.mark_item) : undefined;
  if (ins.mark_item && !mi) throw new Error(`aside ${o.id}: inset mark_item '${ins.mark_item}' is not among its items`);
  const q = prog(t, it.at, INSET_IN_S) * (it.until === undefined ? 1 : 1 - prog(t, it.until, INSET_IN_S));
  if (q <= 0) return null;
  const r = insetRect(ins);
  const art = cardArtRect(o.box as Box, size);
  const dk = TOKENS.color.variant.dark;
  const lx = (x: number) => x - origin.x, ly = (y: number) => y - origin.y;   // frame px -> the card's own px
  let marks: React.ReactNode = null;
  if (ins.mark) {
    const [mx0, my0, mx1, my1] = ins.mark;
    const at = mi ? mi.at : it.at + INSET_IN_S;
    const until = mi ? mi.until ?? it.until : it.until;
    const onInset: CardMark = {kind: 'rect', from: [lx(r.x + (mx0 - ins.crop[0]) * r.k), ly(r.y + (my0 - ins.crop[1]) * r.k)],
      to: [lx(r.x + (mx1 - ins.crop[0]) * r.k), ly(r.y + (my1 - ins.crop[1]) * r.k)], stroke: ins.stroke_inset ?? MARK.stroke};
    const onSpot: CardMark = {kind: 'rect', from: [lx(art.x + mx0 * art.s), ly(art.y + my0 * art.s)],
      to: [lx(art.x + mx1 * art.s), ly(art.y + my1 * art.s)], stroke: ins.stroke_spot ?? NORMAL_STROKE};
    marks = (
      <>
        <CardMarkShape m={onSpot} t={t} at={at} until={until} />
        <CardMarkShape m={onInset} t={t} at={at} until={until} />
      </>
    );
  }
  return (
    <>
      <div style={{position: 'absolute', left: lx(r.x) - INSET_RULE, top: ly(r.y) - INSET_RULE, width: r.w, height: r.h,
        overflow: 'hidden', opacity: q, border: `${INSET_RULE}px solid ${dk.muted}`, borderRadius: 6,
        boxShadow: LAYOUT.panel.shadow, background: dk.body}}>
        <Img src={staticFile(src)} style={{position: 'absolute', left: -ins.crop[0] * r.k, top: -ins.crop[1] * r.k,
          width: size.w * r.k, height: size.h * r.k, maxWidth: 'none'}} />
      </div>
      {marks && <svg width={1} height={1} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible',
        opacity: q}}>{marks}</svg>}
    </>
  );
};

// The asides' pop: up to the peak, then a settle back to 1, each leg on the house curve, so the motion is continuous
// and lands still. `seen` is its opacity, full a fifth of the way up.
const pop = (t: number, start: number, dur: number) => {
  const peak = MOTION.pop.peakScale;
  const up = prog(t, start, dur * 0.57);
  const settle = prog(t, start + dur * 0.57, dur * 0.43);
  return {scale: FROM + (peak - FROM) * up - (peak - 1) * settle, seen: Math.min(1, up * 2.5)};
};

export const Aside: React.FC<{o: AsideLayer}> = ({o}) => {
  const {t, fps} = useEditTime(o.t0);
  const {width, height} = useVideoConfig();
  const L = look(o.variant);
  const m = MOTION.composition.aside;
  const d = MOTION.pop.durationS;
  const it = o.items.find((i) => i.key === 'pop') ?? o.items[0];
  const at = Math.max(o.t0, it?.at ?? o.t0);
  const frame: AsideFrame = o.frame ?? 'oval';
  const video = o.video;
  const art = video ? undefined : o.art;

  // What is drawn, and its shape: the art's opaque box in its own pixels, or the clip's aspect.
  const known = art ? KNOWN[art.main] : undefined;
  const size = art?.size ?? known;
  const content = art?.content ?? known?.content ?? (size ? {x: 0, y: 0, w: size.w, h: size.h} : undefined);
  const aspect = video ? video.aspect ?? 16 / 9 : content ? content.w / content.h : 1;

  // Sizes: the whole aside 25 to 40% of the frame's height, the plate above the label, the art inside the plate.
  let total = Math.min(0.4 * height, Math.max(0.25 * height, o.height ?? DEFAULT_H * height));
  if (o.box) total = Math.min(total, o.box.h);
  const tuck = o.label ? LABEL_H - LABEL_TUCK : 0;
  let plateH = total - tuck;
  let artH = video ? plateH : frame === 'oval' ? plateH / OVAL.h : frame === 'panel' ? plateH / (1 + 2 * PANEL_PAD) : plateH;
  let artW = artH * aspect;
  let plateW = video ? artW : frame === 'oval' ? Math.max(artW * OVAL.w, plateH * 0.9) :
    frame === 'panel' ? artW + 2 * PANEL_PAD * artH : artW;
  const maxW = o.box ? o.box.w : (width - LAYOUT.safePx.left - LAYOUT.safePx.right) * MAX_W;
  if (plateW > maxW) {
    const f = maxW / plateW;
    [plateW, plateH, artW, artH] = [plateW * f, plateH * f, artW * f, artH * f];
  }

  // Time: the plate grows on the word, the art pops just after it; a clip's whole frame pops; the label lands as
  // the pop settles; everything leaves together.
  const plateQ = prog(t, at, d * 0.35);       // the disc grows nearly opaque from small, as the piggy bank's does
  const artPop = pop(t, at + d * 0.12, d * 0.88);
  const framePop = pop(t, at, d);
  const lq = o.label ? prog(t, o.label_at ?? at + d * 0.6, 0.3) : 0;
  const out = exitLeft(t, o.t1, m.outS, fps);

  if (frame === 'card' && art && o.box) {
    const dk = TOKENS.color.variant.dark;
    const q = prog(t, at, CARD_IN_S);
    const marks = (o.items as MarkedItem[]).filter((i) => i.mark);
    return (
      <>
        {o.dim && <AbsoluteFill style={{background: rgba(TOKENS.color.dim, TOKENS.color.dimOpacity * q * out)}} />}
        <div style={{position: 'absolute', left: o.box.x, top: o.box.y, width: o.box.w, height: o.box.h, boxSizing: 'border-box',
          padding: CARD_PAD, opacity: q * out, transform: `scale(${(CARD_FROM + (1 - CARD_FROM) * q) * (OUT_SCALE + (1 - OUT_SCALE) * out)})`,
          transformOrigin: '50% 100%', background: dk.body, borderRadius: 14, border: `${CARD_BORDER}px solid ${dk.muted}`,
          boxShadow: LAYOUT.panel.shadow}}>
          <Img src={staticFile(art.main)} style={{width: '100%', height: '100%', objectFit: 'contain', display: 'block'}} />
          {marks.length > 0 && (
            <svg width={width} height={height} style={{position: 'absolute', left: -o.box.x - CARD_BORDER,
              top: -o.box.y - CARD_BORDER, overflow: 'visible'}}>
              {marks.map((i, k) => <CardMarkShape key={k} m={i.mark as CardMark} t={t} at={i.at} until={i.until}
                stroke={o.mark_stroke} />)}
            </svg>
          )}
          {(o.insets ?? []).map((ins, k) => {
            if (!size) throw new Error(`aside ${o.id}: an inset needs the art's size (art.size, or data/aside_art.json)`);
            return <CardInset key={`inset${k}`} o={o} ins={ins} size={size} src={art.main} t={t}
              origin={{x: (o.box as Box).x + CARD_BORDER, y: (o.box as Box).y + CARD_BORDER}} />;
          })}
        </div>
      </>
    );
  }

  const plateStyle: React.CSSProperties = {position: 'absolute', left: 0, top: 0, width: plateW, height: plateH};
  let body: React.ReactNode;
  if (video) {
    const mask = `radial-gradient(ellipse closest-side, ${rgba(L.panel, 1)} 74%, ${rgba(L.panel, 0)} 100%)`;
    const clip = (
      <Sequence from={Math.round((at - o.t0) * fps)} layout="none">
        <OffthreadVideo src={staticFile(video.main)} trimBefore={Math.round((video.from ?? 0) * fps)} muted
          style={{width: '100%', height: '100%', objectFit: 'cover', display: 'block'}} />
      </Sequence>
    );
    const shown = {opacity: framePop.seen, transform: `scale(${framePop.scale})`};
    body = frame === 'panel' ? (
      <div style={{...plateStyle, ...shown}}>
        <Panel variant={o.variant} style={{width: '100%', height: '100%', padding: 0, overflow: 'hidden'}}>{clip}</Panel>
      </div>
    ) : (
      <div style={{...plateStyle, ...shown, overflow: 'hidden', borderRadius: frame === 'oval' ? '50%' : 0,
        ...(frame === 'oval' ? {maskImage: mask, WebkitMaskImage: mask} : {})}}>{clip}</div>
    );
  } else if (art) {
    const s = content ? artW / content.w : 1;
    const img = content && size ? (
      <Img src={staticFile(art.main)} style={{position: 'absolute', left: -content.x * s, top: -content.y * s,
        width: size.w * s, height: size.h * s, maxWidth: 'none'}} />
    ) : (
      <Img src={staticFile(art.main)} style={{width: '100%', height: '100%', objectFit: 'contain'}} />
    );
    body = (
      <>
        {frame !== 'none' && (
          <div style={{...plateStyle, opacity: Math.min(1, plateQ * 4), transform: `scale(${0.15 + 0.85 * plateQ})`}}>
            <Panel variant={o.variant} style={{width: '100%', height: '100%', padding: 0,
              ...(frame === 'oval' ? {borderRadius: '50%'} : {})}}>{null}</Panel>
          </div>
        )}
        <div style={{position: 'absolute', left: (plateW - artW) / 2, top: (plateH - artH) / 2, width: artW,
          height: artH, opacity: artPop.seen, transform: `scale(${artPop.scale})`, transformOrigin: '50% 60%',
          filter: frame === 'none' ? `drop-shadow(${LAYOUT.panel.shadow})` : undefined}}>
          <div style={{position: 'relative', width: '100%', height: '100%', overflow: 'hidden'}}>{img}</div>
        </div>
      </>
    );
  }

  return (
    <Placed box={o.box} edge={o.edge} fallback="right">
      <div style={{position: 'relative', width: plateW, height: plateH + tuck, flex: 'none', opacity: out,
        transform: `scale(${OUT_SCALE + (1 - OUT_SCALE) * out})`}}>
        {body}
        {o.label && (
          <div style={{position: 'absolute', left: 0, right: 0, top: plateH - LABEL_TUCK, display: 'flex',
            justifyContent: 'center', opacity: lq, transform: `translateY(${(1 - lq) * MOTION.risePx * 0.5}px)`}}>
            <Panel variant={o.variant} style={{height: LABEL_H, padding: '0 28px', display: 'flex', alignItems: 'center',
              whiteSpace: 'nowrap'}}>
              <div style={{...FONT.heading, fontSize: SIZE.heading, lineHeight: lh(SIZE.heading), color: L.heading}}>{o.label}</div>
            </Panel>
          </div>
        )}
      </div>
    </Placed>
  );
};

export type AsideProps = PreviewProps<AsideLayer>;

// Spot 9's aside (00:06:48:02): "When you upload a file, Quick Sight stores the data there", the SPICE jars.
export const ASIDE_SAMPLE: AsideProps = {durationInFrames: 150, fps: 30, width: 1920, height: 1080, still: '',
  layer: {id: 'aside-spice', layout: 'aside', t0: 0.5, t1: 4.5, variant: 'dark',
    art: {main: 'spice_jars_gemini-nano-banana-2.1_alpha.png'}, items: [{key: 'pop', text: 'spice jars', at: 0.6}],
    edge: 'right'}};

export const AsidePreview: React.FC<AsideProps> = ({still, layer}) => (
  <PreviewStage still={still} t0={layer.t0} t1={layer.t1}><Aside o={layer} /></PreviewStage>
);
