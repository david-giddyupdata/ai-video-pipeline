import React from 'react';
import {Img, staticFile} from 'remotion';
import {FONT, prog, TOKENS} from './kit';
import type {OpeningArtAside} from './OpeningArt';
import TL from './data/tj_intro_e1.json';

// R496: 02-B (Table)'s intro, idea E1, a map that drills down (research/overlay_build/tj1_intros/E/, David's pick),
// ported from its preview (E/remotion/DrillIntroPreview.tsx) without the final's layers and without its own exit
// (OpeningArt's way out). The house dark panel (brown, muted-gold rule, R397) beside David is a window onto
// blender/e1_drill.py's render: six segments, each played from its beat and held on its last frame until the next; the
// house chips name the level each word names (Dest Region's three, then Texas, then Dallas), placed on the render's own
// projected points (data/tj_intro_e1.json). t: seconds since the piece's start (its word less lead_s: the panel comes
// in); a.beats: each segment's start, in seconds from there (stage.BEAT_PIECES "tj_drill_e1": levels, region, state,
// city, big questions, small ones). a.files.frames: the frames' folder (the motion library's tj1_intro_e1/e1).

type Seg = 'drop' | 'region' | 'state' | 'city' | 'big' | 'small';
const ORDER: Seg[] = ['drop', 'region', 'state', 'city', 'big', 'small'];
const SEGS = TL.segments as Record<Seg, [number, number]>;
const LAND = TL.landings as {thud: number; clacks: number[]; pin: number};
const ANCHORS = TL.anchors as unknown as Record<string, Record<string, [number, number]>>;
const RES = TL.resolution as [number, number];
const PANEL = {x: 100, y: 160, w: 590, h: 430};
const CX0 = 402, CY0 = 388;                         // OPENING_ART's tj_drill_e1 cx, cy: the preview's own place
const SCALE = PANEL.w / RES[0];                      // the 1180 x 860 render at 0.5
const PANEL_IN_S = 0.45;
const FPS = 30;
const B = TOKENS.color.brand;
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
const pad3 = (n: number) => String(n).padStart(3, '0');

// the Blender frame at t: each segment from its start, held on its last frame until the next starts
const blenderFrame = (at: Record<Seg, number>, t: number) => {
  let n = 0;
  for (const s of ORDER) {
    if (t < at[s]) break;
    const [f0, f1] = SEGS[s];
    n = Math.min(f1, f0 + Math.floor((t - at[s]) * FPS + 1e-6));
  }
  return n;
};

// the house chip (gold, brown text, 8.3:1), a little pop in and a fade out
const Chip: React.FC<{text: string; x: number; y: number; k: number; anchor: 'center' | 'left'}> = ({text, x, y, k,
  anchor}) => {
  if (k <= 0.001) return null;
  return (
    <div style={{position: 'absolute', left: x, top: y, opacity: Math.min(1, k * 1.4),
      transform: `translate(${anchor === 'center' ? '-50%' : '0'}, -50%) scale(${lerp(0.82, 1, k)})`,
      transformOrigin: anchor === 'center' ? '50% 50%' : '0% 50%', background: B.gold, color: B.brown,
      borderRadius: 22, padding: '1px 16px 3px', border: `2px solid ${B.mutedGold}`, whiteSpace: 'nowrap',
      boxShadow: '0 5px 12px rgba(0,0,0,0.38)', ...FONT.heading, fontSize: 38, lineHeight: '46px'}}>
      {text}
    </div>
  );
};

export const TjDrillE1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const bs = a.beats ?? [];
  const at = Object.fromEntries(ORDER.map((s, j) => [s, bs[j] ?? 0])) as Record<Seg, number>;
  // the preview's moments, from the segments' starts (E/scripts/make_props.py)
  const f2t = (s: Seg, f: number) => at[s] + (f - SEGS[s][0]) / FPS;
  const clacks = LAND.clacks.map((f) => f2t('region', f));
  const pin = f2t('city', LAND.pin);
  const broken = f2t('state', SEGS.state[1]);
  const rolled = f2t('big', SEGS.big[0] + 14);
  const regionOff = at.state + 0.1, bigOff = at.big + 0.1;   // the preview's "state" + 0.05 and "big" + 0.05
  const CHIPS: Record<string, [number, number][]> = {
    West: [[clacks[0], regionOff], [rolled, at.small + 0.1]],
    Central: [[clacks[1], regionOff], [rolled, at.small + 0.1]],
    East: [[clacks[2], regionOff], [rolled, at.small + 0.1]],
    Texas: [[broken - 0.2, bigOff], [at.small + 0.3, 1e9]],
    Dallas: [[pin + 0.08, bigOff], [at.small + 0.35, 1e9]],
  };
  const chipK = (name: string) => CHIPS[name].reduce((k, [on, off]) =>
    Math.max(k, Math.min(prog(t, on, 0.18), 1 - prog(t, off, 0.2))), 0);
  const fin = prog(t, 0, PANEL_IN_S);
  const n = blenderFrame(at, t);
  // a slow 2D drift (1.5 %) keeps the held frames alive between the beats, from the drop to the way out
  const outAt = a.t1 - a.t0 - a.outS;
  const drift = 1 + 0.015 * Math.min(1, Math.max(0, (t - at.drop) / Math.max(0.1, outAt - at.drop)));
  const A = n > 0 ? ANCHORS[String(n)] : null;
  const s = SCALE;
  return (
    <div style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080,
      transform: `translate(${a.cx - CX0}px, ${a.cy - CY0}px)`}}>
      <div style={{position: 'absolute', left: PANEL.x, top: PANEL.y, width: PANEL.w, height: PANEL.h, opacity: fin,
        transform: `translate(0px, ${lerp(24, 0, fin)}px)`, transformOrigin: '0% 50%'}}>
        <div style={{position: 'absolute', inset: 0, borderRadius: 16, background: B.brown, overflow: 'hidden',
          border: `3px solid ${B.mutedGold}`, boxSizing: 'border-box', boxShadow: '8px 14px 18px rgba(0,0,0,0.42)'}}>
          <div style={{position: 'absolute', left: -3, top: -3, width: PANEL.w, height: PANEL.h,
            transform: `scale(${drift})`, transformOrigin: '50% 55%'}}>
            {n > 0 ? <Img src={staticFile(`${a.files.frames}/e1_f${pad3(n)}.png`)} style={{position: 'absolute', left: 0,
              top: 0, width: RES[0] * s, height: RES[1] * s}} /> : null}
            {A ? (
              <>
                {['West', 'Central', 'East'].map((r) => (
                  <Chip key={r} text={r} x={A[r][0] * s} y={A[r][1] * s} k={chipK(r)} anchor="center" />
                ))}
                <Chip text="Texas" x={A.Texas[0] * s} y={A.Texas[1] * s} k={chipK('Texas')} anchor="center" />
                <Chip text="Dallas" x={A.Dallas[0] * s + 26} y={A.Dallas[1] * s + 14} k={chipK('Dallas')} anchor="left" />
              </>
            ) : null}
          </div>
          {/* a soft inner edge: the render is cut by the panel, so its edge is shaded as a window's */}
          <div style={{position: 'absolute', inset: 0, borderRadius: 13, boxShadow: 'inset 0 0 18px 6px rgba(30,15,6,0.55)'}} />
        </div>
      </div>
    </div>
  );
};
