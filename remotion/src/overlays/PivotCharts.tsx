import React from 'react';
import {OffthreadVideo, Sequence, staticFile, useVideoConfig} from 'remotion';
import {ACCENT, look, Panel, prog, rgba} from './kit';
import type {OpeningArtAside} from './OpeningArt';

// R403, R405 (Level-Aware's "And unlike the table calculations you add from a field's menu, which only work in pivot
// tables, they work in any visual.", David's pick: research/overlay_build/qs1clac/brainstorm_r1/ideas_r1/
// IDEA_1_3_combined_r1.mp4, "looks good"): two pieces in the same place, one after the other with a plain cut.
//   pivot_lock      idea 1's pivot table in the house panel with a gold padlock at its top right corner: the panel pops in
//                   on "pivot tables" and the lock appears 0.35 s later; it holds, locked, until the stage cuts it on
//                   "any" (OPENING_ART's outS 0). Ported from that file's remotion/Ideas.tsx (PivotMini, Lock, Opens
//                   before "any"). (a.cx, a.cy: its place; a.w, a.h: the panel)
//   blender_charts  idea 3's four chart types in 3D (blender/charts.py), rising one every 6 frames from its word and
//                   turning slowly, played from a transparent WebM whose last frame holds (the motion library's
//                   opening_blender_charts.webm). (a.size: its width; a.files.clip)

const L = look('dark');
const GOLD = L.heading, WELL = L.well;
const COPPER = '#9a582b';
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;

// the pivot table: a header row in gold, a key column in copper, one orange cell (Ideas.tsx's PivotMini, lit)
const PivotMini: React.FC<{w: number; h: number}> = ({w, h}) => {
  const cols = 4, rows = 5, cw = w / cols, rh = h / rows;
  return (
    <svg width={w} height={h}>
      {Array.from({length: rows}).map((_, r) => Array.from({length: cols}).map((__, c) => {
        const head = r === 0, key = c === 0, hot = r === 2 && c === 3;
        return <rect key={`${r}-${c}`} x={c * cw + 3} y={r * rh + 3} width={cw - 6} height={rh - 6} rx={6}
          fill={hot ? ACCENT : head ? GOLD : key ? COPPER : WELL} stroke={head || key ? 'none' : rgba(GOLD, 0.35)} strokeWidth={2} />;
      }))}
    </svg>
  );
};

// a padlock, closed, in gold with the dark panel's colour inside (Ideas.tsx's Lock at open 0)
const Lock: React.FC<{size: number}> = ({size}) => (
  <svg width={size} height={size * 1.25} viewBox="0 0 80 100">
    <path d="M 20 46 V 30 a 20 20 0 0 1 40 0 V 46" fill="none" stroke={GOLD} strokeWidth={9} strokeLinecap="round" />
    <rect x={8} y={44} width={64} height={50} rx={10} fill={GOLD} />
    <circle cx={40} cy={64} r={7} fill={L.panel} />
    <rect x={37} y={66} width={6} height={14} rx={3} fill={L.panel} />
  </svg>
);

export const PIVOT_POP_S = 0.25;      // the panel's pop (Ideas.tsx's pop: prog over 0.25 s)
export const PIVOT_LOCK_AT_S = 0.35;  // the lock appears this long after the panel's word, over PIVOT_LOCK_IN_S
export const PIVOT_LOCK_IN_S = 0.2;
export const LOCK_SIZE = 84;
export const PIVOT_W = 500, PIVOT_H = 410;   // the panel (stage.OPENING_ART pivot_lock's w, h)

export const PivotLock: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const w = a.w ?? PIVOT_W, h = a.h ?? PIVOT_H;          // the stage always gives them (Fable's L1)
  const pin = prog(t, 0, PIVOT_POP_S);
  return (
    <div style={{position: 'absolute', left: a.cx - w / 2, top: a.cy - h / 2, width: w, height: h, opacity: pin,
      transform: `scale(${lerp(0.92, 1, pin)})`}}>
      <Panel variant="dark" style={{position: 'absolute', inset: 0, padding: 0}}><div /></Panel>
      <div style={{position: 'absolute', left: 30, top: 30}}><PivotMini w={w - 60} h={h - 60} /></div>
      <div style={{position: 'absolute', right: -26, top: -40, opacity: prog(t, PIVOT_LOCK_AT_S, PIVOT_LOCK_IN_S),
        filter: 'drop-shadow(0 6px 8px rgba(0,0,0,0.45))'}}>
        <Lock size={LOCK_SIZE} />
      </div>
    </div>
  );
};

export const CHARTS_ASPECT = 480 / 600;   // the Blender film's frame

export const BlenderCharts: React.FC<{a: OpeningArtAside; t: number}> = ({a}) => {
  const {fps} = useVideoConfig();
  const w = a.size, h = a.size * CHARTS_ASPECT;
  return (
    <div style={{position: 'absolute', left: a.cx - w / 2, top: a.cy - h / 2, width: w, height: h,
      filter: 'drop-shadow(0 10px 14px rgba(0,0,0,0.5))'}}>
      <Sequence from={Math.round(a.t0 * fps)} layout="none">
        <OffthreadVideo src={staticFile(a.files.clip)} transparent muted style={{width: w, height: h, display: 'block'}} />
      </Sequence>
    </div>
  );
};
