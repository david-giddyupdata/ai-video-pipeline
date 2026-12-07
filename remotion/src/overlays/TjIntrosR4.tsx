import React from 'react';
import {Img, staticFile} from 'remotion';
import {FONT, look, prog, TOKENS} from './kit';
import type {OpeningArtAside} from './OpeningArt';
import TL from './data/tj_intros_r4.json';

// Module 04's intro pieces (the build of David's 14:08 review, 2026-11-09; research/overlay_build/tj1_intros/R4/, his
// picks L1, A1, S1 of research/reviews/tj104?_round1/INTRO_IDEAS_r1.md). The same house dark panel as TjIntrosR2B.tsx
// (brown, the muted-gold rule, G1's place, its slow 1.5 % drift; the light look below for an aside that asks for it),
// holding a Blender render played in segments, each from
// its beat and held on its last frame until the next starts, frame 1 from the piece's start; the house's gold pills
// and every word and number drawn here. No exit of its own (OpeningArt's way out). t: seconds since the piece's start
// (its word less lead_s); a.beats: each segment's start in seconds from there (stage.BEAT_PIECES); a.files.frames: the
// frames' folder in the motion library (CATALOG.md). Places inside a piece are the render's own projected points
// (data/tj_intros_r4.json, from each render's <prefix>_timeline.json).
// The review of 2026-11-10 (R541 to R544; research/overlay_build/tj1_intros/R5/): 04-A's L1b and 04-C's S2 are the
// same pieces redone straight on (new entries in the data, found by their frames' folder); an aside's variant "light"
// draws the panel, its rule, the pills and the labels in the style file's light look (the house's cream panel), for a
// piece whose marks are rendered for a light panel.

type Piece = {frames: string; segments: Record<string, [number, number]>; prefix: string; resolution: [number, number];
  pills: Record<string, [number, number]>; labels?: Record<string, [number, number]>;
  months_pre?: [number, number][]; months_post?: [number, number][]; ribbon_years?: Record<string, [number, number]>;
  swatches?: Record<string, string>; sort_ease_frames?: number; tag_in?: number[]; counts?: number[];
  codes?: string[]};
const PIECES = TL as unknown as Record<string, Piece>;
const PANEL = {x: 100, y: 150, w: 590, h: 460};
const CX0 = 402, CY0 = 392;                         // OPENING_ART's cx, cy for these pieces (G1's place)
const PANEL_IN_S = 0.4;
const FPS = 30;
const B = TOKENS.color.brand;
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
const pad3 = (n: number) => String(n).padStart(3, '0');
const DATA_TXT: React.CSSProperties = {...FONT.data, fontSize: 27, lineHeight: '32px', color: B.cream, whiteSpace: 'nowrap'};

// the piece for an aside: the entry whose "frames" is the stage's folder (the named default only for an aside that
// names no folder). A folder the data doesn't know throws: playing another piece's segments over it would ask for
// frames it doesn't have (stage.frames_whole stops the plan first; Fable 5.2's review of 2026-11-10, 3)
const pieceFor = (a: OpeningArtAside, fallback: string) => {
  if (!a.files.frames) return PIECES[fallback] as Piece;
  const p = Object.values(PIECES).find((q) => q.frames === a.files.frames);
  if (!p) throw new Error(`data/tj_intros_r4.json has no entry for the frames folder ${a.files.frames}`);
  return p as Piece;
};

// a piece's segments in the order they play: by first frame, whatever order the data's keys are in (and whatever a
// render names them: S1's third is "storm", S2's "seasons")
const segOrder = (p: Piece) => Object.entries(p.segments).sort((x, y) => x[1][0] - y[1][0]).map(([k]) => k);

// the Blender frame at t: each segment from its start (at[s]), held on its last frame until the next starts; frame 1
// before the first
const blenderFrame = (p: Piece, order: string[], at: number[], t: number) => {
  let n = 1;
  order.forEach((s, j) => {
    if (t < at[j]) return;
    const [f0, f1] = p.segments[s];
    n = Math.min(f1, f0 + Math.floor((t - at[j]) * FPS + 1e-6));
  });
  return n;
};

// The panel, its render and its slow 1.5 % drift (TjIntrosR2B's), with `inner` drawn over the render inside the drift
// (labels that stay on the render) and children over the panel in its padding box's pixels
const PanelRender: React.FC<{a: OpeningArtAside; t: number; p: Piece; n: number; driftFrom: number;
  children?: React.ReactNode; inner?: React.ReactNode}> = ({a, t, p, n, driftFrom, children, inner}) => {
  const fin = prog(t, 0, PANEL_IN_S);
  const outAt = a.t1 - a.t0 - a.outS;
  const drift = 1 + 0.015 * Math.min(1, Math.max(0, (t - driftFrom) / Math.max(0.1, outAt - driftFrom)));
  const scale = PANEL.w / p.resolution[0];
  const light = a.variant === 'light';
  const L = look(a.variant);
  // R612 (the intro's side layout, pipeline.edit.stage side_item): a.k scales the whole panel about its place, so the
  // render shows nearer its own size on the right side; without it, the panel as it always was
  const k = a.k ?? 1;
  return (
    <div style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080,
      transform: `translate(${a.cx - CX0}px, ${a.cy - CY0}px)` + (k === 1 ? '' : ` scale(${k})`),
      ...(k === 1 ? {} : {transformOrigin: `${CX0}px ${CY0}px`})}}>
      <div style={{position: 'absolute', left: PANEL.x, top: PANEL.y, width: PANEL.w, height: PANEL.h, opacity: fin,
        transform: `translate(0px, ${lerp(24, 0, fin)}px)`}}>
        <div style={{position: 'absolute', inset: 0, borderRadius: 16, background: light ? L.panel : B.brown,
          overflow: 'hidden', border: `3px solid ${light ? L.rule : B.mutedGold}`, boxSizing: 'border-box',
          boxShadow: '8px 14px 18px rgba(0,0,0,0.42)'}}>
          <div style={{position: 'absolute', left: -3, top: -3, width: PANEL.w, height: PANEL.h,
            transform: `scale(${drift})`, transformOrigin: '50% 50%'}}>
            {n > 0 ? <Img src={staticFile(`${a.files.frames}/${p.prefix}_f${pad3(n)}.png`)} style={{position: 'absolute',
              left: 0, top: 0, width: p.resolution[0] * scale, height: p.resolution[1] * scale}} /> : null}
            {inner}
          </div>
          <div style={{position: 'absolute', inset: 0, borderRadius: 13,
            boxShadow: light ? 'inset 0 0 18px 6px rgba(67,38,19,0.10)' : 'inset 0 0 18px 6px rgba(30,15,6,0.55)'}} />
          {children}
        </div>
      </div>
    </div>
  );
};

// The house pill (G1's: gold, brown text 8.3:1, the heading font at 38 px), centred on (x, y) in panel pixels, with
// TjIntrosR2B's swatch (a colour the pill names) as its icon
// (light: the light look's chip, teal with cream text, its border the chip's own colour). drop: how far above its
// place it starts (26 px; less for a pill near the panel's top, which would be cut by the panel's edge on its way in)
const PILL_HALF_H = 29;                             // 48 px line + 6 px padding + 4 px border, halved
const Pill: React.FC<{x: number; y: number; k: number; swatch?: string; text: string; light?: boolean; drop?: number}> =
  ({x, y, k, swatch, text, light, drop = 26}) => {
    if (k <= 0) return null;
    const L = look(light ? 'light' : 'dark');
    const [bg, fg, rule] = light ? [L.chip, L.chipText, L.chip] : [B.gold, B.brown, B.mutedGold];
    return (
      <div style={{position: 'absolute', left: x, top: y, opacity: Math.min(1, k * 2),
        transform: `translate(-50%, -50%) translateY(${lerp(-drop, 0, k)}px)`, display: 'flex', alignItems: 'center', gap: 8,
        background: bg, color: fg, borderRadius: 26, padding: '2px 22px 4px 14px', border: `2px solid ${rule}`,
        whiteSpace: 'nowrap', boxShadow: '0 6px 14px rgba(0,0,0,0.4)', ...FONT.heading, fontSize: 38, lineHeight: '48px'}}>
        {swatch ? <div style={{width: 22, height: 22, borderRadius: 4, background: swatch, border: `2px solid ${fg}`,
          flex: 'none'}} /> : null}
        {text}
      </div>
    );
  };

// a label in the data font (cream; the light look's body colour on the light panel) at a render point (panel px),
// centred or left-aligned, fading in
const Label: React.FC<{x: number; y: number; k: number; text: string; left?: boolean; light?: boolean; copper?: boolean}> =
  ({x, y, k, text, left, light, copper}) => (
    k <= 0 ? null : (
      <div style={{position: 'absolute', left: x, top: y, opacity: k, transform: `translate(${left ? '0' : '-50%'}, -50%)`,
        ...DATA_TXT, ...(light ? {color: look('light').body} : {}), ...(copper && !light ? {color: '#ffb066'} : {})}}>{text}</div>
    ));

// 04-A (Continuous Line), idea L1: a glossy line draws itself over a floor of months, then one unbroken green line over
// five separate blue year blocks. Beats (stage.BEAT_PIECES "tj_line_l1"): [draw, fall, trend, continuous, discrete] on
// "shows" (the first: "it shows growth"), "falls", "trend", "continuous", "discrete". The floor of month tiles shows from
// the piece's start (frame 1). On "continuous" the "Continuous" pill (a green swatch) comes in under the line as it
// turns green; on "discrete" the "Discrete" pill (a blue swatch) over the blocks as they snap together, and the five
// years under them (a.name, a.tag override the two pills' words).
export const TjLineL1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const p = pieceFor(a, 'l1');
  const bs = a.beats ?? [0, 0, 0, 0, 0];
  const n = blenderFrame(p, segOrder(p), bs, t);     // draw, fall, trend, continuous, discrete
  const kCont = prog(t, bs[3] + 0.45, 0.3);
  const kDisc = prog(t, bs[4] + 0.45, 0.3);
  const kYears = prog(t, bs[4] + 0.35, 0.3);
  const [cx, cy] = p.pills.continuous;
  const [dx, dy] = p.pills.discrete;
  const light = a.variant === 'light';
  const sw = p.swatches ?? {};                       // the render's own green and blue (L1's, where the data has none)
  return (
    <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]} inner={
      <>{Object.entries(p.labels ?? {}).map(([y, [x, yy]]) =>
        <Label key={y} x={x} y={yy} k={kYears} text={y} light={light} />)}</>}>
      <Pill x={cx} y={cy} k={kCont} swatch={sw.continuous ?? '#5cc27a'} text={a.name ?? 'Continuous'} light={light} />
      <Pill x={dx} y={dy} k={kDisc} swatch={sw.discrete ?? '#7eaee0'} text={a.tag ?? 'Discrete'} light={light} />
    </PanelRender>
  );
};

// a small gold tag (the house gold, brown text in the data font at 27 px) centred on a render point (panel px), fading in:
// it names the layer it sits on
const Tag: React.FC<{x: number; y: number; k: number; text: string}> = ({x, y, k, text}) => (
  k <= 0 ? null : (
    <div style={{position: 'absolute', left: x, top: y, opacity: k, transform: 'translate(-50%, -50%)', ...FONT.data,
      fontSize: 27, lineHeight: '32px', background: B.gold, color: B.brown, borderRadius: 10, padding: '1px 10px 3px 10px',
      border: `2px solid ${B.mutedGold}`, whiteSpace: 'nowrap', boxShadow: '0 3px 8px rgba(0,0,0,0.45)'}}>{text}</div>
  ));

// 04-B (Continuous Area), idea A1: the tangle settles into layers. Beats (stage.BEAT_PIECES "tj_area_a1"): [tangle,
// stack, sort, bottom] on "into" ("tangles into a mess"), "stacked", "sort", "busiest". The panel is empty until the
// tangle's ribbons rise in from the first beat; on "stacked" they settle into the A-to-Z stack and the "Stacked area"
// pill (the term card's words, G27; a.name overrides) comes in over the top; on "sort" the layers slide past each
// other into size order; on "busiest" the three at the base brighten with dark keylines and gold tags name them
// (p.tags: each on its own layer, at a month of its own so none overlaps).
export const TjAreaA1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const p = pieceFor(a, 'a1');
  const bs = a.beats ?? [0, 0, 0, 0];
  const n = blenderFrame(p, segOrder(p), bs, t);     // tangle, stack, sort, bottom
  const kPill = prog(t, bs[1] + 0.5, 0.3);
  const kTags = prog(t, bs[3] + 0.15, 0.25);
  const [px, py] = p.pills.stacked;
  return (
    <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]} inner={
      <>{Object.entries(p.labels ?? {}).map(([s, [x, y]]) => <Tag key={s} x={x} y={y} k={kTags} text={s} />)}</>}>
      <Pill x={px} y={py} k={kPill} text={a.name ?? 'Stacked area'} light={a.variant === 'light'} />
    </PanelRender>
  );
};

// smoothstep, as the house kit's ease keys Blender by hand
const smooth = (k: number) => {
  const c = Math.min(1, Math.max(0, k));
  return c * c * (3 - 2 * c);
};

// 04-C (Discrete Bar), idea S1: the year's weather in twelve bars. Beats (stage.BEAT_PIECES "tj_season_s1"): [split,
// bars, storm, sort] on "twelve" ("split into the twelve months"), "Bars", "seasonality", "once" ("once they're sorted
// by size"). From the piece's start a ribbon of 36 month tiles (2021 to 2023 in the video's year colours) with the
// three years over it; on "twelve" it breaks and the tiles stack into twelve month columns (the years fade, the
// months' initials come in under the columns); on "Bars" each column grows into its stacked bar; on "seasonality" a
// storm cloud strikes July's bar and the "Seasonality" pill comes in (the term card's words, G27; a.name overrides);
// on "once" the bars slide into size order, the initials riding with them (the render's own ease, frame by frame).
// S2 (R544, the review of 2026-11-10): the same piece straight on, and on "seasonality" four season pictures (a sun, a
// snowflake, a flower, a leaf) pop in over their months, with an underline in each season's colour under its months'
// initials; they are in the render and ride with the bars as they sort.
const MONTH_INITIALS = ['J', 'F', 'M', 'A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D'];
export const TjSeasonS1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const p = pieceFor(a, 's1');
  const bs = a.beats ?? [0, 0, 0, 0];
  const order = segOrder(p);                          // split, bars, the storm or the seasons, sort
  const n = blenderFrame(p, order, bs, t);
  const kYears = 1 - prog(t, bs[0] + 0.1, 0.25);
  const kMonths = prog(t, bs[0] + 0.9, 0.3);
  const kPill = prog(t, bs[2] + 0.45, 0.3);
  const light = a.variant === 'light';
  const f0 = p.segments[order[3]][0];
  const ks = t < bs[3] ? 0 : smooth((n - f0) / (p.sort_ease_frames ?? 20));
  const pre = p.months_pre ?? [];
  const post = p.months_post ?? pre;
  const [sx, sy] = p.pills.season;
  return (
    <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]} inner={<>
      {Object.entries(p.ribbon_years ?? {}).map(([y, [x, yy]]) =>
        <Label key={y} x={x} y={yy} k={kYears} text={y} light={light} />)}
      {pre.map(([x, y], m) => <Label key={m} x={lerp(x, post[m][0], ks)} y={lerp(y, post[m][1], ks)} k={kMonths}
        text={MONTH_INITIALS[m]} light={light} />)}
    </>}>
      <Pill x={sx} y={sy} k={kPill} text={a.name ?? 'Seasonality'} light={light}
        drop={Math.min(26, Math.max(0, sy - PILL_HALF_H))} />
    </PanelRender>
  );
};

// 05-A (Row vs Agg), idea A1: flight cards in two lanes (the build of 2026-11-10, research/overlay_build/tj1_intros/R6/).
// Beats (stage.BEAT_PIECES "tj_flight_a1"): [split, work, merge, check] on "row-level", "The" ("The other is an
// aggregate calculation"), "aggregate", "right" ("keeps your numbers right"). The cards stream in, peel into two lanes
// (left: each divides by its own 1 and lights copper; right: two trays) and the "Row-level" pill comes in over the left
// lane with the split; on the work beat the left cards stack into one tall column (its total, 14,954,122 miles, written
// over it) and the right lane's cards pour into the Distance and Flights trays (named under them) under the
// "Aggregate" pill; on "aggregate" the trays merge into one glowing token that reads "866 mi per flight"; on "right" a
// green check lands on it. The two pills carry the term card's words (G27; a.name and a.tag override them); every
// word and number is drawn here, on the points data/tj_intros_r4.json holds (from the render's a1_timeline.json).
export const TjFlightA1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const p = pieceFor(a, 'a1f');
  const bs = a.beats ?? [0, 0, 0, 0];
  const n = blenderFrame(p, segOrder(p), bs, t);     // split, work, merge, check
  const L = p.labels ?? {};
  const light = a.variant === 'light';
  const kLeft = prog(t, bs[0] + 0.1, 0.3);
  const kRight = prog(t, bs[1] + 0.05, 0.3);
  const kTotal = prog(t, bs[1] + 0.85, 0.3);
  const kBins = prog(t, bs[1] + 0.1, 0.3) * (1 - prog(t, bs[2] + 0.05, 0.2));
  const kToken = prog(t, bs[2] + 0.52, 0.2);
  const [lx, ly] = L.head_left;
  const [rx, ry] = L.head_right;
  const [tx, ty] = L.token;
  return (
    <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]} inner={<>
      <Label x={L.total[0]} y={L.total[1]} k={kTotal} text="14,954,122 mi" light={light} copper />
      <Label x={L.bin_dist[0]} y={L.bin_dist[1]} k={kBins} text="Distance" light={light} />
      <Label x={L.bin_fl[0]} y={L.bin_fl[1]} k={kBins} text="Flights" light={light} />
      {kToken > 0 ? (
        <div style={{position: 'absolute', left: tx, top: ty, opacity: kToken, transform: 'translate(-50%, -50%)',
          textAlign: 'center', color: B.brown, whiteSpace: 'nowrap'}}>
          <div style={{...FONT.heading, fontSize: 40, lineHeight: '42px'}}>866</div>
          <div style={{...FONT.data, fontSize: 27, lineHeight: '30px'}}>mi per flight</div>
        </div>) : null}
    </>}>
      <Pill x={lx} y={ly} k={kLeft} text={a.name ?? 'Row-level'} light={light} drop={Math.min(26, Math.max(0, ly - PILL_HALF_H))} />
      <Pill x={rx} y={ry} k={kRight} text={a.tag ?? 'Aggregate'} light={light} drop={Math.min(26, Math.max(0, ry - PILL_HALF_H))} />
    </PanelRender>
  );
};

// 05-B (Row Level), idea B1: A1's flight cards sorted into three lanes (the build of 2026-11-11, research/overlay_build/
// tj1_intros/R6/blender/b1_flight.py; David's pick in research/reviews/tj105b_round1/INTRO_IDEAS_r1.md). Beats
// (stage.BEAT_PIECES "tj_flight_b1"): [switch, lanes, light, bars] on "sort", "long", "row-level", "split". The cards
// stream into a deck over a three-way switch; on "long" they drop one at a time into the Long, Medium and Short lanes by
// their distance, each lane's copper tag coming in as its first card passes the switch (the data's tag_in, seconds from
// the lanes beat); on "row-level" they light one at a time and the "Row-level" pill comes in where the deck was (it
// carries the term card's words, G27; a.name overrides it); on "split" each lane falls into a bar of January 1's flights,
// its count over it. Every word and number but the cards' own is drawn here, on the points data/tj_intros_r4.json holds
// (from the render's b1_timeline.json).
const B1_TAGS = ['Long', 'Medium', 'Short'];
const COPPER_TXT = '#ffb066';
export const TjFlightB1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const p = pieceFor(a, 'b1f');
  const bs = a.beats ?? [0, 0, 0, 0];
  const n = blenderFrame(p, segOrder(p), bs, t);     // switch, lanes, light, bars
  const L = p.labels ?? {};
  const light = a.variant === 'light';
  const tagIn = p.tag_in ?? [0.2, 0.6, 1.2];
  const counts = p.counts ?? [5476, 6282, 5507];
  const kPill = prog(t, bs[2] + 0.1, 0.3);
  const kCount = prog(t, bs[3] + 0.35, 0.25);
  const [px, py] = L.pill;
  return (
    <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]} inner={<>
      {B1_TAGS.map((name, k) => {
        const [x, y] = L[`tag_${k}`];
        const kt = prog(t, bs[1] + tagIn[k], 0.25);
        return kt <= 0 ? null : (
          <div key={name} style={{position: 'absolute', left: x, top: y, opacity: kt,
            transform: `translate(-50%, -50%) translateY(${lerp(-10, 0, kt)}px)`, ...FONT.heading, fontSize: 34,
            lineHeight: '40px', whiteSpace: 'nowrap', color: light ? look('light').body : COPPER_TXT}}>{name}</div>);
      })}
      {counts.map((c, k) => (
        <Label key={k} x={L[`count_${k}`][0]} y={L[`count_${k}`][1]} k={kCount} text={c.toLocaleString('en-US')}
          light={light} />))}
    </>}>
      <Pill x={px} y={py} k={kPill} text={a.name ?? 'Row-level'} light={light} drop={Math.min(26, Math.max(0, py - PILL_HALF_H))} />
    </PanelRender>
  );
};

// 05-C (Combo Chart), idea C1: A1's and B1's flight cards dealt into daily piles that merge into one dual axis chart
// (the build of 2026-11-11, research/overlay_build/tj1_intros/R6/blender/c1_stacks.py; David's pick in
// research/reviews/tj105c_round1/INTRO_IDEAS_r1.md). Beats (stage.BEAT_PIECES "tj_flight_c1"): [split, worst, share] on
// "delayed", "worst", "share". A CANCELLED card and a DELAYED card (their stamps the render's) deal one pile a day,
// January 13 to 17; on "worst" the two January 15 piles hop and glow and "Jan 15" comes in under each; on "share" the
// two sets slide onto one timeline (one "Jan 15" under the day), a ruler draws on each side with its numbers (left 0 and
// 3,000 for cancelled, right 0 and 7,000 for delayed: the video's two axes), the solid and dotted lines thread the piles'
// tops and the "Dual axis" pill comes in where the cards were (it carries the term card's words, G27; a.name overrides
// it). Every word and number but the stamps is drawn here, on the points data/tj_intros_r4.json holds (from the
// render's c1_timeline.json).
export const TjFlightC1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const p = pieceFor(a, 'c1f');
  const bs = a.beats ?? [0, 0, 0];
  const n = blenderFrame(p, segOrder(p), bs, t);     // split, worst, share
  const L = p.labels ?? {};
  const light = a.variant === 'light';
  const kDates = prog(t, bs[1] + 0.15, 0.3) * (1 - prog(t, bs[2], 0.2));
  const kDate = prog(t, bs[2] + 0.55, 0.3);
  const kRule = prog(t, bs[2] + 0.6, 0.3);
  const kPill = prog(t, bs[2] + 0.8, 0.3);
  const [px, py] = L.pill;
  return (
    <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]} inner={<>
      <Label x={L.jan15_can[0]} y={L.jan15_can[1]} k={kDates} text="Jan 15" light={light} copper />
      <Label x={L.jan15_del[0]} y={L.jan15_del[1]} k={kDates} text="Jan 15" light={light} copper />
      <Label x={L.jan15[0]} y={L.jan15[1]} k={kDate} text="Jan 15" light={light} copper />
      <Label x={L.rule_l0[0]} y={L.rule_l0[1]} k={kRule} text="0" light={light} />
      <Label x={L.rule_l1[0]} y={L.rule_l1[1]} k={kRule} text="3,000" light={light} />
      <Label x={L.rule_r0[0]} y={L.rule_r0[1]} k={kRule} text="0" light={light} />
      <Label x={L.rule_r1[0]} y={L.rule_r1[1]} k={kRule} text="7,000" light={light} />
    </>}>
      <Pill x={px} y={py} k={kPill} text={a.name ?? 'Dual axis'} light={light} drop={Math.min(26, Math.max(0, py - PILL_HALF_H))} />
    </PanelRender>
  );
};

// 05-D (Scatterplot), idea D1: the module's flight cards gathered into one small stack per airport that becomes a
// scatterplot (the build of 2026-11-11, research/overlay_build/tj1_intros/R6/blender/d1_scatter.py; David's pick in
// research/reviews/tj105d_round1/INTRO_IDEAS_r1.md). Beats (stage.BEAT_PIECES "tj_flight_d1"): [gather, across, up,
// mark, together] on "airports", "across", "up", "mark", "together". Three cards an airport fly in and gather into six
// stacks on a copper floor rule, each front card printed with its code (the render's); on "across" each slides right to
// its delayed flights, on "up" it rises by its cancelled flights (January 2024, both scales from 0, no numbers shown);
// on "mark" each folds into a glowing ring and its code comes in beside it, on the side away from the line; on
// "together" the least-squares line draws through the rings and the "Scatterplot" pill comes in at the top left (it
// carries the term card's words, G27; a.name overrides it). The codes and the pill are drawn here, on the points
// data/tj_intros_r4.json holds (from the render's d1_timeline.json).
export const TjFlightD1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const p = pieceFor(a, 'd1f');
  const bs = a.beats ?? [0, 0, 0, 0, 0];
  const n = blenderFrame(p, segOrder(p), bs, t);     // gather, across, up, mark, together
  const L = p.labels ?? {};
  const light = a.variant === 'light';
  const codes = p.codes ?? ['SAN', 'MIA', 'LAX', 'CLT', 'DEN', 'DFW'];
  const kCodes = prog(t, bs[3] + 0.45, 0.3);
  const kPill = prog(t, bs[4] + 0.5, 0.3);
  const [px, py] = L.pill;
  return (
    <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]} inner={<>
      {codes.map((c) => (
        <Label key={c} x={L[`code_${c}`][0]} y={L[`code_${c}`][1]} k={kCodes} text={c} light={light} />))}
    </>}>
      <Pill x={px} y={py} k={kPill} text={a.name ?? 'Scatterplot'} light={light} drop={Math.min(26, Math.max(0, py - PILL_HALF_H))} />
    </PanelRender>
  );
};

// R576 (David, 2026-11-14): the intro art made in three.js (research/overlay_build/tj1_r14_intros/three/), first wired in
// for 07-B's B-K1 by job B of research/tj1_r14. A three.js piece draws its own words, pills and tags in its frames (no
// labels here), on a transparent ground, so it is only the house panel and its frames played in segments, each from
// its beat (stage.BEAT_PIECES, a steps "beats_on" word each) and held on its last frame until the next. Any three.js
// piece plays here: a name in OpeningArt's table, an entry in data/tj_intros_r4.json found by its frames folder
// (segments from the piece's data/beats_r14.json), and the stage's OPENING_ART, BEAT_PIECES and FRAMES_DATA entries.
export const TjThreeFrames: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const p = pieceFor(a, '');
  const order = segOrder(p);
  const bs = a.beats ?? order.map(() => 0);
  const n = blenderFrame(p, order, bs, t);
  // job A of research/tj1_r14 (07-A's A-K1): a piece whose frames carry no term pill names its pills in the data
  // ("pills": {text: [x, y]} in panel px, "pill_on": {text: the segment whose beat brings it in}); each comes in 0.1 s
  // after that beat, as 05-B's does, and stays. B-K1's pill is in its frames ("pills": {}), so it draws none here
  const on = (p as Piece & {pill_on?: Record<string, string>}).pill_on ?? {};
  const pills = Object.entries(p.pills ?? {}).map(([text, [x, y]]) => {
    const j = Math.max(0, order.indexOf(on[text] ?? order[0]));
    return <Pill key={text} x={x} y={y} k={prog(t, (bs[j] ?? 0) + 0.1, 0.3)} text={a.name ?? text}
      light={a.variant === 'light'} />;
  });
  return <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]} inner={pills.length ? <>{pills}</> : undefined} />;
};

// 06-B (Treemap), idea F1 in Blender EEVEE tuned (David's pick, R575; research/overlay_build/tj106_intros/blender/
// f1_treemap.py, rendered with eevee_tune.py's settled values), wired by job W of research/tj1_r14 (R576). Beats
// (stage.BEAT_PIECES "tj_treemap_f1"): [gather, split, treemap, sized] on "all" (from the piece's start, as the
// preview David picked), "split", "treemap", "sized". The render draws the cards, the slab, its crack into four region
// tiles, the state tiles and the three lifted plates with their names; here, as make_preview.py's over_f1 drew them in
// that preview: the four region tags (the house gold tag) 20 frames into "split", gone over 6 frames from "treemap";
// the "Treemap" pill 6 frames into "treemap" (a.name overrides); on "sized" the three biggest states' flights, one tag
// each under its plate, 10 frames apart from frame 8. Tags and pill in the house heading font (David, 2026-11-12: no
// typewriter-style labels), at the preview's sizes halved (the panel shows the 1180 px render at 590).
const TagH: React.FC<{x: number; y: number; k: number; text: string}> = ({x, y, k, text}) => (
  k <= 0 ? null : (
    <div style={{position: 'absolute', left: x, top: y, opacity: k, transform: 'translate(-50%, -50%)', ...FONT.heading,
      fontSize: 27, lineHeight: '34px', background: B.gold, color: B.brown, borderRadius: 10, padding: '0px 10px',
      whiteSpace: 'nowrap', boxShadow: '0 3px 8px rgba(0,0,0,0.45)'}}>{text}</div>
  ));

export const TjTreemapF1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const p = pieceFor(a, 'f1e') as Piece & {regions?: string[]; lift?: string[]; lift_flights?: Record<string, number>};
  const bs = a.beats ?? [0, 0, 0, 0];
  const n = blenderFrame(p, segOrder(p), bs, t);     // gather, split, treemap, sized
  const L = p.labels ?? {};
  const fr = (k: number) => k / FPS;
  const kRegion = prog(t, bs[1] + fr(20), fr(8)) * (1 - prog(t, bs[2], fr(6)));
  const kPill = prog(t, bs[2] + fr(6), fr(8));
  const regions = p.regions ?? ['East', 'Central', 'West', 'Other'];
  const lift = p.lift ?? ['Texas', 'California', 'Florida'];
  const [px, py] = L.pill;
  return (
    <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]} inner={<>
      {regions.map((r) => (
        <TagH key={r} x={L[`region_${r}`][0]} y={L[`region_${r}`][1]} k={kRegion} text={r} />))}
      {lift.map((s, k) => (
        <TagH key={s} x={L[`tag_${s}`][0]} y={L[`tag_${s}`][1]} k={prog(t, bs[3] + fr(10 * k + 8), fr(6))}
          text={(() => {                 // a state without its count fails, as a missing label point does (Fable W, C3)
            const v = p.lift_flights?.[s];
            if (v === undefined) throw new Error(`f1e: no lift_flights for ${s}`);
            return v.toLocaleString('en-US');
          })()} />))}
    </>}>
      <Pill x={px} y={py} k={kPill} text={a.name ?? 'Treemap'} light={a.variant === 'light'}
        drop={Math.min(26, Math.max(0, py - PILL_HALF_H))} />
    </PanelRender>
  );
};
