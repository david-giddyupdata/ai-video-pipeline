import React from 'react';
import {Img, staticFile} from 'remotion';
import {FONT, prog, TOKENS} from './kit';
import type {OpeningArtAside} from './OpeningArt';
import TL from './data/tj_intros_r2b.json';

// The 2026-11-07 batch's intro pieces built by blender-B (research/overlay_build/tj1_intros/R2B/, David's picks of the
// round 1 reviews' ideas: 02-D D1, 03-D D1, 03-A I1). Each is the house dark panel (brown, muted-gold rule, R397, as
// G1's) holding a Blender render played in segments, each from its beat and held on its last frame until the next
// starts, with the house's gold pills drawn here. No exit of its own (OpeningArt's way out). t: seconds since the
// piece's start (its first word less lead_s: the panel comes in); a.beats: each segment's start, in seconds from there
// (stage.BEAT_PIECES); a.files.frames: the frames' folder in the motion library (CATALOG.md). Times inside a piece
// are from its README (research/overlay_build/tj1_intros/R2B/README.md).

type Piece = {segments: Record<string, [number, number]>; prefix: string; resolution: [number, number];
  offset?: [number, number]};                      // the render and its labels moved in the panel (panel px)
const PIECES = TL as unknown as Record<string, Piece>;
const PANEL = {x: 100, y: 150, w: 590, h: 460};
const CX0 = 402, CY0 = 392;                         // OPENING_ART's cx, cy for these pieces (G1's place)
const PANEL_IN_S = 0.4;
const FPS = 30;
const B = TOKENS.color.brand;
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
const pad3 = (n: number) => String(n).padStart(3, '0');

// the Blender frame at t: each segment from its start (at[s]), held on its last frame until the next starts
const blenderFrame = (p: Piece, order: string[], at: number[], t: number) => {
  let n = 0;
  order.forEach((s, j) => {
    if (t < at[j]) return;
    const [f0, f1] = p.segments[s];
    n = Math.min(f1, f0 + Math.floor((t - at[j]) * FPS + 1e-6));
  });
  return n;
};

// The panel, its render and its slow 1.5 % drift (G1's), with children drawn over the render in panel pixels
const PanelRender: React.FC<{a: OpeningArtAside; t: number; p: Piece; n: number; driftFrom: number;
  children?: React.ReactNode; inner?: React.ReactNode}> = ({a, t, p, n, driftFrom, children, inner}) => {
  const fin = prog(t, 0, PANEL_IN_S);
  const outAt = a.t1 - a.t0 - a.outS;
  const drift = 1 + 0.015 * Math.min(1, Math.max(0, (t - driftFrom) / Math.max(0.1, outAt - driftFrom)));
  const scale = PANEL.w / p.resolution[0];
  return (
    <div style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080,
      transform: `translate(${a.cx - CX0}px, ${a.cy - CY0}px)`}}>
      <div style={{position: 'absolute', left: PANEL.x, top: PANEL.y, width: PANEL.w, height: PANEL.h, opacity: fin,
        transform: `translate(0px, ${lerp(24, 0, fin)}px)`}}>
        <div style={{position: 'absolute', inset: 0, borderRadius: 16, background: B.brown, overflow: 'hidden',
          border: `3px solid ${B.mutedGold}`, boxSizing: 'border-box', boxShadow: '8px 14px 18px rgba(0,0,0,0.42)'}}>
          <div style={{position: 'absolute', left: -3, top: -3, width: PANEL.w, height: PANEL.h,
            transform: `scale(${drift})`, transformOrigin: '50% 50%'}}>
            <div style={{position: 'absolute', left: p.offset?.[0] ?? 0, top: p.offset?.[1] ?? 0, width: PANEL.w,
              height: PANEL.h}}>
              {n > 0 ? <Img src={staticFile(`${a.files.frames}/${p.prefix}_f${pad3(n)}.png`)} style={{position: 'absolute',
                left: 0, top: 0, width: p.resolution[0] * scale, height: p.resolution[1] * scale}} /> : null}
              {inner}
            </div>
          </div>
          <div style={{position: 'absolute', inset: 0, borderRadius: 13, boxShadow: 'inset 0 0 18px 6px rgba(30,15,6,0.55)'}} />
          {children}
        </div>
      </div>
    </div>
  );
};

// The house pill (G1's: gold, brown text 8.3:1, the heading font at 38 px), centred on (x, y) in panel pixels
const Pill: React.FC<{x: number; y: number; k: number; icon?: React.ReactNode; text: string; glow?: number}> = (
  {x, y, k, icon, text, glow = 0}) => (k <= 0 ? null : (
  <div style={{position: 'absolute', left: x, top: y, opacity: Math.min(1, k * 2),
    transform: `translate(-50%, -50%) translateY(${lerp(-26, 0, k)}px)`, display: 'flex', alignItems: 'center', gap: 8,
    background: B.gold, color: B.brown, borderRadius: 26, padding: '2px 22px 4px 14px', border: `2px solid ${B.mutedGold}`,
    whiteSpace: 'nowrap', boxShadow: `0 6px 14px rgba(0,0,0,0.4)${glow > 0 ? `, 0 0 ${18 * glow}px ${6 * glow}px rgba(228,196,147,${0.55 * glow})` : ''}`,
    ...FONT.heading, fontSize: 38, lineHeight: '48px'}}>
    {icon}
    {text}
  </div>
));

// Tableau's mark-type icons on the Marks card's layer rows, drawn: a filled map's shape and a circle
const MapIcon: React.FC = () => (
  <svg width={30} height={30} viewBox="0 0 24 24" style={{flex: 'none'}}>
    <path d="M3 7 L8 4 L13 6 L20 4 L21 15 L16 19 L11 17 L4 19 Z" fill={B.brown} />
  </svg>
);
const CircleIcon: React.FC = () => (
  <svg width={28} height={28} viewBox="0 0 24 24" style={{flex: 'none'}}>
    <circle cx={12} cy={12} r={8.5} fill="none" stroke={B.brown} strokeWidth={3} />
  </svg>
);

// 02-D (Map Levels), idea D1: G1's regions with the airport layer dropping onto them. Beats (stage.BEAT_PIECES
// "tj_layers_d1"): [tilt, drop, stack] on "level", "layer", "layers". The "Dest Region" pill comes in under the map as
// the tilt settles; the "Dest" pill over the glass layer as it lands above the map; on the stack the "Dest" pill drops
// beside "Dest Region", the two layers' names together under the one map (a.name, a.tag override the two names).
export const TjLayersD1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const p = PIECES.d2;
  const bs = a.beats ?? [0, 0, 0];
  const n = blenderFrame(p, ['tilt', 'drop', 'stack'], bs, t);
  const kReg = prog(t, bs[0] + 0.45, 0.3);
  const kDest = prog(t, bs[1] + 0.45, 0.3);
  const kStack = prog(t, bs[2] + 0.2, 0.45);          // the pills into one row as the layer lands (its 0.53 s)
  const yRow = 414;
  // settled row: [Dest][Dest Region], centred; before the stack, Dest Region alone at the bottom, Dest at the top
  const regX = lerp(PANEL.w / 2, PANEL.w / 2 + 78, kStack);
  const destX = lerp(PANEL.w / 2, PANEL.w / 2 - 172, kStack);
  const destY = lerp(46, yRow, kStack);
  return (
    <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]}>
      <Pill x={regX} y={yRow} k={kReg} icon={<MapIcon />} text={a.name ?? 'Dest Region'} />
      <Pill x={destX} y={destY} k={kDest} icon={<CircleIcon />} text={a.tag ?? 'Dest'} />
    </PanelRender>
  );
};

// 03-D (Box-and-Whisker), idea D1: one average breaks into its cities. Beats (stage.BEAT_PIECES "tj_box_d1"): [rise,
// spread, box, whiskers] on "average" (the second), "spread", "middle", "whiskers". With the bar: a "West" pill, the
// house pill "AVG(Taxi Out)" over the bar and its value at its end (Tableau's West bar, 17.5); on "spread" they go as
// the bar breaks into West's 91 cities, the axis's numbers slide with the render's axis as it drops its zero (0 to 24
// becomes 10 to 23), and "91 cities" joins the West pill. Every number is Remotion's (the data font at 27 px), placed
// on the render's own projected points (data/tj_intros_r2b.json d3), inside the drift so they stay on the render.
// The 2026-11-09 batch (David's review): an entry whose "frames" is the stage's folder is used for it (d3b: zoomed to
// the whiskers, no "ticks", so no axis numbers); any other folder keeps d3, so older builds draw as they did.
type BoxPiece = Piece & {value: number; bar: {end: [number, number]; mid: [number, number]}; axis_y?: number;
  ticks?: Record<string, Record<string, number>>; frames?: string};
const DATA_TXT: React.CSSProperties = {...FONT.data, fontSize: 27, lineHeight: '32px', color: B.cream, whiteSpace: 'nowrap'};

export const TjBoxD1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  // a piece without "frames" must not match an aside without one (undefined === undefined): guarded (Fable, R108)
  const p = ((a.files.frames && Object.values(PIECES).find((q) => (q as BoxPiece).frames === a.files.frames))
    ?? PIECES.d3) as BoxPiece;
  const bs = a.beats ?? [0, 0, 0, 0];
  const n = blenderFrame(p, ['rise', 'spread', 'box', 'whiskers'], bs, t);
  const [s0, s1] = p.segments.spread;
  const tk = p.ticks?.[String(Math.min(s1, Math.max(s0 - 1, n)))];
  const kWest = prog(t, bs[0] + 0.15, 0.3);
  const kBar = prog(t, bs[0] + 0.45, 0.3) * (1 - prog(t, bs[1], 0.2));
  const kCities = prog(t, bs[1] + 0.95, 0.3);
  const kOld = prog(t, bs[0] + 0.4, 0.3) * (1 - Math.min(1, Math.max(0, (n - s0) / 5)));
  const kNew = n >= s1 - 6 ? Math.min(1, (n - (s1 - 6)) / 6) : 0;
  const label = (v: number, k: number) => {
    const x = tk?.[String(v)];
    return k <= 0 || x === undefined || x < 16 || x > PANEL.w - 16 ? null : (
      <div key={v} style={{position: 'absolute', left: x, top: (p.axis_y ?? 0) + 12, transform: 'translateX(-50%)', opacity: k,
        ...DATA_TXT}}>{v}</div>);
  };
  return (
    <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]} inner={
      <>
        {[0, 4, 8, 12, 16, 20, 24].map((v) => label(v, kOld))}
        {[10, 12, 14, 16, 18, 20, 22].map((v) => label(v, kNew))}
        {kBar > 0 ? (
          <div style={{position: 'absolute', left: p.bar.end[0] + 14, top: p.bar.end[1] - 4, transform: 'translateY(-50%)',
            opacity: kBar, ...DATA_TXT, fontSize: 30, color: B.gold}}>{p.value.toFixed(1)}</div>) : null}
      </>}>
      <Pill x={p.bar.mid[0] + (p.offset?.[0] ?? 0)} y={p.bar.mid[1] - 62 + (p.offset?.[1] ?? 0)} k={kBar} text="AVG(Taxi Out)" />
      <Pill x={96} y={50} k={kWest} text={a.name ?? 'West'} />
      {kCities > 0 ? (
        <div style={{position: 'absolute', left: 168, top: 50, transform: 'translateY(-50%)', opacity: kCities,
          ...DATA_TXT}}>{a.tag ?? '91 cities'}</div>) : null}
    </PanelRender>
  );
};

// 03-A (Side-by-Side Bar), idea I1: a plane's two taxis, then the two bars. Beats (stage.BEAT_PIECES "tj_taxi_i1"):
// [taxi, takeoff, landing, bars, longer] on "taxiing" (the first), "takeoff", 0.9 s before "landing" (the plane
// touches down on the word), "Side" (the third: "Side by side") and "longer". The apron and the plane at its gate show
// from the piece's start (frame 1). A "Taxi Out" pill with Tableau's orange comes in as the plane taxis out, a "Taxi In"
// pill with its blue as it touches down; on the bars both go and the bars' own labels and values come in (the video's
// averages, its colours: Taxi In 6.1, Taxi Out 18.3 minutes), placed on the render's projected points.
type TaxiPiece = Piece & {values: {in: number; out: number}; bars: Record<string, [number, number]>};
const Swatch: React.FC<{color: string}> = ({color}) => (
  <div style={{width: 22, height: 22, borderRadius: 4, background: color, border: `2px solid ${B.brown}`, flex: 'none'}} />
);

export const TjTaxiI1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const p = PIECES.a3 as TaxiPiece;
  const bs = a.beats ?? [0, 0, 0, 0, 0];
  const n = Math.max(1, blenderFrame(p, ['taxi', 'takeoff', 'landing', 'bars', 'glow'], bs, t));
  const gone = 1 - prog(t, bs[3], 0.3);
  const kOut = prog(t, bs[0] + 0.15, 0.3) * gone;
  const kIn = prog(t, bs[2] + 0.95, 0.3) * gone;
  const kLab = prog(t, bs[3] + 0.55, 0.3);
  const kValIn = prog(t, bs[3] + 0.6, 0.25);
  const kValOut = prog(t, bs[3] + 0.8, 0.25);
  const b = p.bars;
  const txt = (x: number, y: number, k: number, s: string, right = false, color: string = B.cream) => (k <= 0 ? null : (
    <div style={{position: 'absolute', left: x, top: y, opacity: k, transform: `translate(${right ? '-100%' : '0'}, -50%)`,
      ...DATA_TXT, color}}>{s}</div>));
  return (
    <PanelRender a={a} t={t} p={p} n={n} driftFrom={bs[0]} inner={
      <>
        {txt(b.in_start[0] - 12, b.in_end[1], kLab, 'Taxi In', true)}
        {txt(b.out_start[0] - 12, b.out_end[1], kLab, 'Taxi Out', true)}
        {txt(b.in_end[0] + 12, b.in_end[1], kValIn, p.values.in.toFixed(1), false, B.gold)}
        {txt(b.out_end[0] + 12, b.out_end[1], kValOut, p.values.out.toFixed(1), false, B.gold)}
        {txt(b.out_start[0], b.out_end[1] + 66, kLab, 'average minutes', false, B.cream)}
      </>}>
      <Pill x={120} y={52} k={kOut} icon={<Swatch color="#e8892f" />} text="Taxi Out" />
      <Pill x={PANEL.w - 120} y={52} k={kIn} icon={<Swatch color="#517aa5" />} text="Taxi In" />
    </PanelRender>
  );
};
