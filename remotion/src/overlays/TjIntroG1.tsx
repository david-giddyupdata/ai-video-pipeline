import React from 'react';
import {Img, staticFile} from 'remotion';
import {FONT, prog, TOKENS} from './kit';
import type {OpeningArtAside} from './OpeningArt';
import TL from './data/tj_intro_g1.json';

// R498: 02-A (Groups)'s intro, idea G1, the map splits into regions (research/overlay_build/tj1_intros/G/, David's
// pick), ported from its preview (G/remotion/GroupIntroPreview.tsx) without the final's layers and without its own exit
// (OpeningArt's way out). The house dark panel (brown, muted-gold rule, R397) beside David holds blender/g1_regions.py's
// render: five segments, each played from its beat and held on its last frame until the next (the grey lower 48 tilting
// in, West, Central and East rising in 02-A's colours, a paperclip landing across the three); then a "Dest Region"
// pill with Tableau's paperclip drops in under the map. t: seconds since the piece's start (its word less lead_s: the
// panel comes in); a.beats: in seconds from there (stage.BEAT_PIECES "tj_regions_g1": three regions, West, Central,
// East, a group, makes one). a.files.frames: the frames' folder (the motion library's tj1_intro_g1/g1).

type Seg = 'tilt' | 'west' | 'central' | 'east' | 'clip';
const ORDER: Seg[] = ['tilt', 'west', 'central', 'east', 'clip'];
const SEGS = TL.segments as Record<Seg, [number, number]>;
const RES = TL.resolution as [number, number];
const PANEL = {x: 100, y: 150, w: 590, h: 460};
const CX0 = 402, CY0 = 392;                         // OPENING_ART's tj_regions_g1 cx, cy: the preview's own place
const SCALE = PANEL.w / RES[0];                      // the 1180 x 920 render at 0.5
const PANEL_IN_S = 0.4;
const PILL_S = 0.24, PILL_Y = 378.1;                 // the pill's drop, and its place under the map (the preview's)
const FPS = 30;
const B = TOKENS.color.brand;
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
const pad3 = (n: number) => String(n).padStart(3, '0');

const blenderFrame = (at: Record<Seg, number>, t: number) => {
  let n = 0;
  for (const s of ORDER) {
    if (t < at[s]) break;
    const [f0, f1] = SEGS[s];
    n = Math.min(f1, f0 + Math.floor((t - at[s]) * FPS + 1e-6));
  }
  return n;
};

// Tableau's group icon: a paperclip, drawn
const Clip: React.FC<{color: string}> = ({color}) => (
  <svg width={30} height={34} viewBox="0 0 24 28" style={{flex: 'none'}}>
    <path d="M15.5 7 V20 a3.5 3.5 0 0 1 -7 0 V5.5 a5 5 0 0 1 10 0 V19.5 a6.5 6.5 0 0 1 -13 0 V9" fill="none"
      stroke={color} strokeWidth={2.4} strokeLinecap="round" />
  </svg>
);

export const TjRegionsG1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const bs = a.beats ?? [];
  const at = Object.fromEntries(ORDER.map((s, j) => [s, bs[j] ?? 0])) as Record<Seg, number>;
  const pillAt = bs[5] ?? 0;
  const fin = prog(t, 0, PANEL_IN_S);
  const n = blenderFrame(at, t);
  // a slow 2D drift (1.5 %) keeps the held frames alive, from the tilt to the way out
  const outAt = a.t1 - a.t0 - a.outS;
  const drift = 1 + 0.015 * Math.min(1, Math.max(0, (t - at.tilt) / Math.max(0.1, outAt - at.tilt)));
  const kp = prog(t, pillAt, PILL_S);
  // the pill drops 34 px onto its place, a small squash as it lands
  const land = t >= pillAt + PILL_S ? Math.sin(Math.PI * Math.min(1, (t - pillAt - PILL_S) / 0.16)) : 0;
  return (
    <div style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080,
      transform: `translate(${a.cx - CX0}px, ${a.cy - CY0}px)`}}>
      <div style={{position: 'absolute', left: PANEL.x, top: PANEL.y, width: PANEL.w, height: PANEL.h, opacity: fin,
        transform: `translate(0px, ${lerp(24, 0, fin)}px)`, transformOrigin: '0% 50%'}}>
        <div style={{position: 'absolute', inset: 0, borderRadius: 16, background: B.brown, overflow: 'hidden',
          border: `3px solid ${B.mutedGold}`, boxSizing: 'border-box', boxShadow: '8px 14px 18px rgba(0,0,0,0.42)'}}>
          <div style={{position: 'absolute', left: -3, top: -3, width: PANEL.w, height: PANEL.h,
            transform: `scale(${drift})`, transformOrigin: '50% 50%'}}>
            {n > 0 ? <Img src={staticFile(`${a.files.frames}/g1_f${pad3(n)}.png`)} style={{position: 'absolute', left: 0,
              top: 0, width: RES[0] * SCALE, height: RES[1] * SCALE}} /> : null}
          </div>
          <div style={{position: 'absolute', inset: 0, borderRadius: 13, boxShadow: 'inset 0 0 18px 6px rgba(30,15,6,0.55)'}} />
          {kp > 0 && bs.length > 5 ? (
            <div style={{position: 'absolute', left: '50%', top: PILL_Y, opacity: Math.min(1, kp * 2),
              transform: `translate(-50%, ${lerp(-34, 0, kp * kp) - 50}%) scale(${1 + 0.05 * land}, ${1 - 0.07 * land})`,
              transformOrigin: '50% 100%', display: 'flex', alignItems: 'center', gap: 8, background: B.gold, color: B.brown,
              borderRadius: 26, padding: '2px 22px 4px 14px', border: `2px solid ${B.mutedGold}`, whiteSpace: 'nowrap',
              boxShadow: '0 6px 14px rgba(0,0,0,0.4)', ...FONT.heading, fontSize: 38, lineHeight: '48px'}}>
              <Clip color={B.brown} />
              {a.name ?? 'Dest Region'}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};
