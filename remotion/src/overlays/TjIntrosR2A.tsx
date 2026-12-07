import React from 'react';
import {Img, staticFile} from 'remotion';
import {FONT, prog, TOKENS} from './kit';
import type {OpeningArtAside} from './OpeningArt';
import H1 from './data/tj_intro_h1.json';
import BB from './data/tj_intro_bb.json';
import K1 from './data/tj_intro_k1.json';

// The 2026-11-07 batch's intro pieces built by blender-A (research/overlay_build/tj1_intros/R2A/, on the house Blender
// kit, Global Assets/motion-library/blender_kit/). Each is a house dark panel beside David holding its Blender render,
// played in segments, each from its beat and held on its last frame until the next (as TjIntroG1.tsx); the text is
// drawn here, at the render's own anchors. t: seconds since the piece's start (its word less lead_s: the panel comes
// in); a.beats: in seconds from there (stage.BEAT_PIECES); a.files.frames: the frames' folder in the motion library.

const B = TOKENS.color.brand;
const FPS = 30;
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
const pad3 = (n: number) => String(n).padStart(3, '0');
const PANEL_IN_S = 0.4;
const CREAM = '#f8f6f3';                            // the house cream (B1's codes), 12.8:1 on the brown

// The frame of a segmented render at t: each segment [f0, f1] plays from its start time and holds on f1.
const segFrame = (order: string[], at: Record<string, number>, segs: Record<string, number[]>, t: number) => {
  let n = 0;
  for (const s of order) {
    if (t < at[s]) break;
    const [f0, f1] = segs[s];
    n = Math.min(f1, f0 + Math.floor((t - at[s]) * FPS + 1e-6));
  }
  return n;
};

// The house dark panel (brown, muted-gold rule, R397) at the piece's place: fades and rises in over PANEL_IN_S; its
// children drawn in panel px (the render's own, 1:1), the inner shade over them. clipTop / clipBottom (px) pull its
// top and bottom edges in while its content stays put (BB's shrink); settle scales it about its centre (K1's settle).
const HousePanel: React.FC<{a: OpeningArtAside; t: number; box: {x: number; y: number; w: number; h: number};
  cx0: number; cy0: number; under?: React.ReactNode; children: React.ReactNode; clipTop?: number; clipBottom?: number;
  settle?: number}> = ({a, t, box, cx0, cy0, under, children, clipTop = 0, clipBottom = 0, settle = 1}) => {
  const fin = prog(t, 0, PANEL_IN_S);
  return (
    <div style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080,
      transform: `translate(${a.cx - cx0}px, ${a.cy - cy0}px)`}}>
      <div style={{position: 'absolute', left: box.x, top: box.y + clipTop, width: box.w,
        height: box.h - clipTop - clipBottom, opacity: fin,
        transform: `translate(0px, ${lerp(24, 0, fin)}px) scale(${settle})`, transformOrigin: '50% 50%'}}>
        <div style={{position: 'absolute', inset: 0, borderRadius: 16, background: B.brown, overflow: 'hidden',
          border: `3px solid ${B.mutedGold}`, boxSizing: 'border-box', boxShadow: '8px 14px 18px rgba(0,0,0,0.42)'}}>
          <div style={{position: 'absolute', left: -3, top: -3 - clipTop, width: box.w, height: box.h}}>
            {under}
            {children}
          </div>
          <div style={{position: 'absolute', inset: 0, borderRadius: 13, boxShadow: 'inset 0 0 18px 6px rgba(30,15,6,0.55)',
            pointerEvents: 'none'}} />
        </div>
      </div>
    </div>
  );
};

// ---------------------------------------------------------------- H1: 02-C (Highlight Table)

// R2A H1 (research/reviews/tj102c_round1/REVIEW_r1.md's H1, David's pick 2026-11-07): a 4 x 5 grid of the video's own
// AVG(Dep Delay) (Central, East, West, Other by AA, B6, DL, EV, WN; EV-Other empty, as Tableau leaves it) as glossy
// grey tiles dropping onto the panel on "colors"; on "value" a wave colours them with Tableau's reversed Orange-Blue
// Diverging (sampled from the video); on "numbers" the figures brighten; on "pattern" B6's row lifts and a gold ring
// goes round it. a.beats: [colors, value, numbers, pattern] (stage.BEAT_PIECES "tj_grid_h1").
type H1Tile = {r: number; c: number; v: number; color: string; land: number; wave: number; x: number; y: number;
  label: string; ink: string};
const H1_BOX = {x: 100, y: 140, w: 590, h: 490};
const H1_CX0 = 403, H1_CY0 = 399;                   // OPENING_ART's tj_grid_h1 cx, cy
const H1_SEG = H1.segments as Record<string, number[]>;
const H1_TILES = H1.tiles as H1Tile[];
const TXT = 40;                                      // G3: nothing under 40 px beside the full-frame avatar
// R179 (7:1): neither cream nor near-black reaches 7:1 on the ramp's middle oranges (4.2 to 6.9:1, remotion_data.py's
// "contrast"), so a coloured tile's number is cream inside a dark halo (cream on the halo 12.8:1)
const HALO = '0 0 3px rgba(30,16,8,0.95), 0 0 6px rgba(30,16,8,0.8), 0 0 10px rgba(30,16,8,0.5)';

export const TjGridH1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const bs = a.beats ?? [];
  const at = {drop: bs[0] ?? 0, wave: bs[1] ?? 0, lift: bs[3] ?? 0};
  const numAt = bs[2] ?? 0;
  const n = segFrame(['drop', 'wave', 'lift'], at, H1_SEG, t);
  const ft = (seg: 'drop' | 'wave' | 'lift', f: number) => at[seg] + (f - H1_SEG[seg][0]) / FPS;
  const labelsIn = prog(t, at.drop + 0.15, 0.35);
  const bright = prog(t, numAt, 0.25);
  const pulse = t >= numAt ? Math.sin(Math.PI * Math.min(1, (t - numAt) / 0.4)) : 0;
  const lift = prog(t, at.lift, 0.35);
  const ring = prog(t, at.lift + 0.1, 0.3);
  const b6 = H1.b6;
  const b6Tiles = H1_TILES.filter((x) => x.r === b6);
  const rx0 = Math.min(...b6Tiles.map((x) => x.x)) - 64, rx1 = Math.max(...b6Tiles.map((x) => x.x)) + 64;
  const ry = b6Tiles[0]?.y ?? 0;
  return (
    <HousePanel a={a} t={t} box={H1_BOX} cx0={H1_CX0} cy0={H1_CY0}>
      {n > 0 ? <Img src={staticFile(`${a.files.frames}/h1_f${pad3(n)}.png`)} style={{position: 'absolute', left: 0,
        top: 0, width: H1.panel[0], height: H1.panel[1]}} /> : null}
      {H1.cols.map((c: string, i: number) => (
        <div key={c} style={{position: 'absolute', left: H1.colX[i] - 80, width: 160, top: 20, height: 48,
          textAlign: 'center', color: CREAM, opacity: labelsIn, ...FONT.heading, fontSize: TXT,
          lineHeight: '48px'}}>{c}</div>
      ))}
      {H1.rows.map((r: string, i: number) => (
        <div key={r} style={{position: 'absolute', left: 6, width: 80, top: H1.rowY[i] - 24, height: 48,
          textAlign: 'center', opacity: labelsIn, ...FONT.heading, fontSize: TXT, lineHeight: '48px',
          color: i === b6 && ring > 0 ? B.gold : CREAM,
          transform: `scale(${i === b6 ? 1 + 0.08 * ring : 1})`}}>{r}</div>
      ))}
      {ring > 0 ? (
        <div style={{position: 'absolute', left: rx0 - 6, top: ry - 45, width: rx1 - rx0 + 12, height: 90,
          borderRadius: 14, border: `4px solid ${B.gold}`, opacity: ring, boxSizing: 'border-box',
          boxShadow: `0 0 18px 4px rgba(228,196,147,${0.55 * ring})`}} />
      ) : null}
      {H1_TILES.map((x) => {
        const landT = ft('drop', x.land);
        const k = prog(t, landT - 0.03, 0.15);
        if (k <= 0) return null;
        const w = prog(t, ft('wave', x.wave) + 0.08, 0.15);
        const s = (1 + 0.08 * pulse) * (x.r === b6 ? 1 + 0.05 * lift : 1);
        return (
          <div key={`${x.r}-${x.c}`} style={{position: 'absolute', left: x.x - 60, width: 120, top: x.y - 26,
            height: 52, textAlign: 'center', ...FONT.heading, fontSize: TXT, lineHeight: '52px',
            opacity: k * lerp(0.72, 1, bright), transform: `scale(${s})`}}>
            <span style={{position: 'absolute', inset: 0, color: '#432613', opacity: 1 - w}}>{x.label}</span>
            <span style={{position: 'absolute', inset: 0, color: CREAM, opacity: w, textShadow: HALO}}>{x.label}</span>
          </div>
        );
      })}
    </HousePanel>
  );
};

// ---------------------------------------------------------------- BB: 03-B (Bar-in-Bar)

// R2A BB (research/reviews/tj103b_round1/REVIEW_r1.md's H1, "B1's bars, one sliding inside the other", David's pick
// 2026-11-07): B1's glossy bars in the video's colours (Taxi Out orange, Taxi In blue, as its chart), the video's own
// averages by region. Four render segments (bb_barinbar.py): the Taxi Out bars on "bar-in-bar", the thin Taxi In bars
// under them on "one", each rising inside its Taxi Out bar on "inside", the eight rows closing to four on "single";
// then on "saves" the panel's top and bottom close in on the four rows and the legend (BB.shrink: about half its
// height). The legend (Taxi Out, Taxi In) is drawn here, each swatch with its bars. a.beats: [bar-in-bar, one, inside,
// single, saves] (stage.BEAT_PIECES "tj_barinbar_bb").
const BB_BOX = {x: 100, y: 140, w: 590, h: 500};
const BB_CX0 = 403, BB_CY0 = 404;                   // OPENING_ART's tj_barinbar_bb cx, cy
const BB_SEG = BB.segments as Record<string, number[]>;
const BB_SHRINK_S = 0.45;

const Swatch: React.FC<{color: string; thin?: boolean; label: string; on: number}> = ({color, thin, label, on}) => (
  <div style={{display: 'flex', alignItems: 'center', gap: 10, opacity: on, transform: `translateY(${lerp(10, 0, on)}px)`}}>
    <div style={{width: 34, height: thin ? 14 : 30, borderRadius: 5, background: color,
      boxShadow: 'inset 0 2px 3px rgba(255,255,255,0.35), 0 2px 4px rgba(0,0,0,0.4)'}} />
    <span style={{color: CREAM, ...FONT.heading, fontSize: TXT, lineHeight: '48px', whiteSpace: 'nowrap'}}>{label}</span>
  </div>
);

export const TjBarInBarBB: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const bs = a.beats ?? [];
  const at = {out: bs[0] ?? 0, in: bs[1] ?? 0, inside: bs[2] ?? 0, close: bs[3] ?? 0};
  const shrinkAt = bs[4] ?? 0;
  const n = segFrame(['out', 'in', 'inside', 'close'], at, BB_SEG, t);
  const k = prog(t, shrinkAt, BB_SHRINK_S);
  const clipTop = BB.shrink.top * k, clipBottom = (BB.panel[1] - BB.shrink.bottom) * k;
  return (
    <HousePanel a={a} t={t} box={BB_BOX} cx0={BB_CX0} cy0={BB_CY0} clipTop={clipTop} clipBottom={clipBottom}>
      {n > 0 ? <Img src={staticFile(`${a.files.frames}/bb_f${pad3(n)}.png`)} style={{position: 'absolute', left: 0,
        top: 0, width: BB.panel[0], height: BB.panel[1]}} /> : null}
      <div style={{position: 'absolute', left: 0, width: BB.panel[0], top: 12 + clipTop, height: 52, display: 'flex',
        justifyContent: 'center', alignItems: 'center', gap: 40}}>
        <Swatch color={BB.colors.taxi_out} label="Taxi Out" on={prog(t, at.out + 0.1, 0.3)} />
        <Swatch color={BB.colors.taxi_in} thin label="Taxi In" on={prog(t, at.in + 0.1, 0.3)} />
      </div>
    </HousePanel>
  );
};

// ---------------------------------------------------------------- K1: 03-C (Bullet)

// R2A K1 (research/reviews/tj103c_round1/REVIEW_r1.md's K1, "B1's bars turn into bullets", David's pick, liked in his
// review of 2026-11-07): five real destinations' AVG(Taxi Out) as gray bars with their names, a dark line dropping
// onto each at its AVG(Taxi In), each row opening into a side-by-side pair (a ghost Taxi In bar under its bar: ten
// bars, more ink) and closing back into the five bullets (k1_bullets.py's four segments); then the panel settles
// (a 1.5 % dip and back). In place, in the left third: R528's layout isn't needed. a.beats: [bullet chart, short line,
// two bars, so] (stage.BEAT_PIECES "tj_bullets_k1").
const K1_BOX = {x: 100, y: 140, w: 590, h: 490};
const K1_CX0 = 403, K1_CY0 = 399;                   // OPENING_ART's tj_bullets_k1 cx, cy
const K1_SEG = K1.segments as Record<string, number[]>;

export const TjBulletsK1: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const bs = a.beats ?? [];
  const at = {bars: bs[0] ?? 0, lines: bs[1] ?? 0, pairs: bs[2] ?? 0, clean: bs[3] ?? 0};
  const n = segFrame(['bars', 'lines', 'pairs', 'clean'], at, K1_SEG, t);
  const sAt = at.clean + 13 / FPS;                   // the last line back: the settle
  const settle = bs.length > 3 && t >= sAt ? 1 - 0.015 * Math.sin(Math.PI * Math.min(1, (t - sAt) / 0.25)) : 1;
  return (
    <HousePanel a={a} t={t} box={K1_BOX} cx0={K1_CX0} cy0={K1_CY0} settle={settle}>
      {n > 0 ? <Img src={staticFile(`${a.files.frames}/k1_f${pad3(n)}.png`)} style={{position: 'absolute', left: 0,
        top: 0, width: K1.panel[0], height: K1.panel[1]}} /> : null}
    </HousePanel>
  );
};
