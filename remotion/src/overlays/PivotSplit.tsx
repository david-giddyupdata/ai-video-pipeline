import React from 'react';
import {Img, staticFile} from 'remotion';
import {FONT, Panel, prog, rgba, TOKENS} from './kit';
import type {OpeningArtAside} from './OpeningArt';
import BOXES from './data/pivot_split_boxes.json';

// P1, Pivot Table's intro (research/overlay_build/qs1adpivot/intro_ideas_r1/IDEAS_r1.md; David 2026-11-06: "Your P1
// Blender idea is fine."). The house dark panel; Texas's one row as a glossy gold Blender tile slides in ("Texas" and
// "4,047,320" on it); on "split" it cracks into six that move apart, the total fades and "Texas" lifts to the panel's
// heading; on "year" the six rise into bars by year's flights (from zero), each value appearing inside its bar as it
// stops and its year dropping in under it; on the trend beat a gold line draws over the bar tops with Section A's green
// arrowhead (TiltChart.tsx's), which then keeps nudging up. Every word and number is drawn here (the data font, 28 px:
// R414's lesson); the tiles are Blender's frames (a.files: row, split, rise), placed by the faces Blender projected
// (data/pivot_split_boxes.json, from blender/pivot_split.py). t: seconds since the piece's start; a.beats: [split, rise,
// trend] in seconds from it (stage.BEAT_PIECES).

const FPS = 30;
const B = TOKENS.color.brand;
const BROWN = B.brown, GOLD = B.gold, CREAM = B.cream;
const GREEN = '#3cc35a', GREEN_DARK = '#155d27';     // TiltChart.tsx's arrowhead
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
const pad3 = (n: number) => String(n).padStart(3, '0');
const frame = (dir: string, name: string, n: number) => staticFile(`${dir}/${name}_f${pad3(n)}.png`);

type Face = {x0: number; x1: number; top: number; bottom: number; top_c: [number, number]; bot_c: [number, number]};
const BX = BOXES as unknown as {res: [number, number]; scale: number; row: Face; split: Face[][]; rise: Face[][];
  flights: number[]};
const SC = BX.scale;
const AREA_W = BX.res[0] / SC, AREA_H = BX.res[1] / SC;   // 600 x 440: the Blender frames' place, frame px
const PANEL_W = 620, PANEL_H = 452;
const AREA_DX = -AREA_W / 2, AREA_DY = -226;              // the area's top left from the piece's centre (a.cx, a.cy)
const PANEL_DY = -236;                                    // the panel's top from the centre (OPENING_ART's reach)
const SPLIT_N = BX.split.length, RISE_N = BX.rise.length;
const RISE_EACH = 12, RISE_STAGGER = 2;                   // pivot_split.py: each bar's rise, frames apart
const YEARS = ['2020', '2021', '2022', '2023', '2024', '2025'];
const SHORT = BX.flights.map((v) => `${Math.round(v / 1000)}K`);
const FS = 28;                                            // the data font's size (R414: 27 px at least)
const PANEL_IN_S = 0.3, ROW_IN = [0.2, 0.5];              // the panel's pop, the row's slide (from, length)
const DRAW_S = 0.6;                                       // the trend line's drawing (BEAT_PIECES done_s 0.75 with the arrow)

const clipN = (t: number, t0: number, n: number) => Math.min(n, Math.max(1, Math.floor((t - t0) * FPS + 1e-6) + 1));
const px = (f: Face) => ({x0: f.x0 / SC, x1: f.x1 / SC, top: f.top / SC, bottom: f.bottom / SC,
  tc: [f.top_c[0] / SC, f.top_c[1] / SC] as [number, number], bc: [f.bot_c[0] / SC, f.bot_c[1] / SC] as [number, number]});

export const PivotSplit: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const [split, rise, trend] = [0, 1, 2].map((j) => (a.beats ?? [])[j] ?? 0);
  const left = a.cx + AREA_DX, top = a.cy + AREA_DY;
  const pin = prog(t, 0, PANEL_IN_S);
  const slide = prog(t, ROW_IN[0], ROW_IN[1]);
  // which Blender frame: the row until the split; the split's 15 frames; held to the rise; the rise's 24; held
  let src: string;
  let faces: Face[] | null = null;
  if (t < split) {
    src = frame(a.files.row, 'row', 1);
  } else if (t < rise) {
    const n = clipN(t, split, SPLIT_N);
    src = frame(a.files.split, 'split', n);
    faces = BX.split[n - 1];
  } else {
    const n = clipN(t, rise, RISE_N);
    src = frame(a.files.rise, 'rise', n);
    faces = BX.rise[n - 1];
  }
  const row = px(BX.row);
  const totalOut = prog(t, split, 0.12);
  const lift = prog(t, split + 0.05, 0.45);
  const crack = t >= split ? Math.max(0, 1 - (t - split) / 0.18) : 0;
  // "Texas": from the row's left end (on the gold tile, brown) to the panel's heading (gold on the panel)
  const texX = lerp(row.x0 + 18, 22, lift), texY = lerp((row.top + row.bottom) / 2 - FS * 0.62, 18, lift);
  const texColor = lift < 0.2 ? BROWN : GOLD;          // off the tile within 0.1 s: then gold on the panel
  // the bars' finished tops (the rise's last frame): the trend line's points, a little above each top's centre
  const last = BX.rise[RISE_N - 1].map(px);
  const pts = last.map((f) => [f.tc[0], f.tc[1] - 24] as [number, number]);   // clear of the bars' top faces
  const p = prog(t, trend, DRAW_S) * (pts.length - 1);
  const k = Math.min(pts.length - 2, Math.floor(p)), fr = p - k;
  const front: [number, number] = [lerp(pts[k][0], pts[k + 1][0], fr), lerp(pts[k][1], pts[k + 1][1], fr)];
  const drawn = [...pts.slice(0, k + 1), front];
  // past the last bar the arrow carries on a little, along the last segment's direction
  const dir = Math.atan2(pts[k + 1][1] - pts[k][1], pts[k + 1][0] - pts[k][0]);
  const done = t > trend + DRAW_S;
  const bob = done ? Math.sin((t - trend - DRAW_S) * 4.2) * 4 - 3 * prog(t, trend + DRAW_S, 0.4) : 0;
  const arrowIn = prog(t, trend, 0.15);
  const line = drawn.map((q, i) => `${i ? 'L' : 'M'}${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join(' ');
  const as = 26;
  return (
    <div style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080}}>
      <div style={{position: 'absolute', left: a.cx - PANEL_W / 2, top: a.cy + PANEL_DY, width: PANEL_W, height: PANEL_H,
        opacity: pin, transform: `scale(${lerp(0.92, 1, pin)})`, transformOrigin: '50% 50%'}}>
        <Panel variant="dark" style={{position: 'absolute', inset: 0, padding: 0}}><div /></Panel>
      </div>
      <div style={{position: 'absolute', left, top, width: AREA_W, height: AREA_H, opacity: pin}}>
        <div style={{position: 'absolute', left: 0, top: 0, width: AREA_W, height: AREA_H, opacity: slide,
          transform: `translateX(${lerp(-70, 0, slide)}px)`, filter: 'drop-shadow(0 10px 12px rgba(0,0,0,0.45))'}}>
          <Img src={src} style={{width: AREA_W, height: AREA_H}} />
        </div>
        {/* the crack: a white flash along the seams as the pieces part */}
        {crack > 0 && faces ? faces.slice(1).map((f, i) => {
          const g = px(f);
          return <div key={i} style={{position: 'absolute', left: g.x0 - 3, top: g.top - 6, width: 6,
            height: g.bottom - g.top + 12, borderRadius: 3, background: rgba(CREAM, 0.95 * crack),
            boxShadow: `0 0 ${14 * crack}px ${rgba(CREAM, crack)}`}} />;
        }) : null}
        {/* the row's total on its tile, fading as it splits */}
        <div style={{position: 'absolute', left: row.x0, width: row.x1 - row.x0 - 18, top: (row.top + row.bottom) / 2 - FS * 0.62,
          textAlign: 'right', ...FONT.data, fontSize: FS, lineHeight: 1.2, color: BROWN, opacity: slide * (1 - totalOut),
          transform: `translateX(${lerp(-70, 0, slide)}px)`}}>4,047,320</div>
        <div style={{position: 'absolute', left: texX, top: texY, ...FONT.data, fontSize: lerp(FS, 32, lift),
          lineHeight: 1.2, color: texColor, opacity: slide, transform: `translateX(${lerp(-70, 0, slide)}px)`,
          whiteSpace: 'nowrap'}}>Texas</div>
        {/* each value inside its bar as the bar stops; each year under its bar as it starts up */}
        {t >= rise ? last.map((g, i) => {
          const stop = rise + (RISE_STAGGER * i + RISE_EACH) / FPS;
          const start = rise + (RISE_STAGGER * i) / FPS;
          const v = prog(t, stop - 0.08, 0.18), y = prog(t, start, 0.25);
          const f = faces ? px(faces[i]) : g;
          return (
            <React.Fragment key={i}>
              <div style={{position: 'absolute', left: f.tc[0] - 50, width: 100, top: f.top + 12, textAlign: 'center',
                ...FONT.data, fontSize: FS, lineHeight: 1.2, color: BROWN, opacity: v}}>{SHORT[i]}</div>
              <div style={{position: 'absolute', left: g.bc[0] - 50, width: 100, top: g.bottom + 8 - 14 * (1 - y),
                textAlign: 'center', ...FONT.data, fontSize: FS, lineHeight: 1.2, color: CREAM, opacity: y}}>{YEARS[i]}</div>
            </React.Fragment>
          );
        }) : null}
        {t >= trend ? (
          <svg width={AREA_W} height={AREA_H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
            <path d={line} fill="none" stroke={BROWN} strokeWidth={16} strokeLinecap="round" strokeLinejoin="round" />
            <path d={line} fill="none" stroke={GOLD} strokeWidth={9} strokeLinecap="round" strokeLinejoin="round" />
            <g transform={`translate(${front[0]} ${front[1] + bob}) rotate(${(dir * 180) / Math.PI}) scale(${lerp(0.6, 1, arrowIn)})`}
              opacity={arrowIn}>
              <circle r={as * 1.1} fill={GREEN} opacity={done ? 0.14 + 0.08 * Math.sin((t - trend) * 4.2) : 0.14} />
              <path d={`M${as} 0 L${-as * 0.7} ${-as * 0.78} L${-as * 0.35} 0 L${-as * 0.7} ${as * 0.78} Z`} fill={GREEN}
                stroke={GREEN_DARK} strokeWidth={3} strokeLinejoin="round" />
            </g>
          </svg>
        ) : null}
      </div>
    </div>
  );
};
