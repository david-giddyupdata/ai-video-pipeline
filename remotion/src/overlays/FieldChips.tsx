import React from 'react';
import {ACCENT, FONT, prog, TOKENS} from './kit';
import type {OpeningArtAside} from './OpeningArt';

// R397 (Build an Interactive Dashboard's "Dates stored as text can't show a trend, and plain text can't go on a map",
// David's pick: right side 2 of research/overlay_build/qs1a_open/intro_ideas_r1, "PREVIEW_2_tilt_chips_r1.mp4 - I prefer
// this one."): Quick Sight's own field chips in the house panel, the Abc badge Quick Sight shows on a text field.
// `Abc flight_date` slides in, an orange ≠ slams in, a small trend line draws and is struck through in red; then
// `Abc dest_state`, its ≠, and a map pin dropping in, struck through. The panel grows as its rows come in. Ported from
// that preview's QS1AIntroPreview.tsx (RightPiece, kind 'chips'), its own exit left to OpeningArt's. Drawn by OpeningArt
// as the piece field_chips: a.cx, a.cy its place (the panel is CHIPS_W wide), a.chips its six moments in seconds from its
// word (CHIPS_AT_S when absent): row 1's chip, its ≠, its trend; row 2's chip, its ≠, its pin.

export const CHIPS_AT_S = [0, 1.54, 2.15, 3.23, 4.11, 4.4];   // the preview's 12.27 .. 16.67 s, from "Dates" at 12.27 s
export const CHIPS_W = 410;
export const CHIPS_IN_S = 0.35;
export const CHIPS_STRIKE_S = [0.55, 0.5];                     // each strike, after its trend line or pin starts

// The piece's own field (the stage passes it through; OpeningArtAside itself is unchanged).
type ChipsAside = OpeningArtAside & {chips?: number[]};

const B = TOKENS.color.brand;
const GREEN = '#3cc35a', RED = '#d23b2a';
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;

// "≠" as a drawn shape (the accent is for shapes, never text, R180), slamming in with a small shake.
const NotEqual: React.FC<{t: number; at: number; size: number}> = ({t, at, size}) => {
  const k = prog(t, at, 0.22);
  const shake = t > at && t < at + 0.35 ? Math.sin((t - at) * 60) * 3 * (1 - (t - at) / 0.35) : 0;
  return (
    <svg width={size} height={size} viewBox="0 0 60 60" style={{opacity: k, transform: `translateX(${shake}px) scale(${lerp(1.6, 1, k)})`,
      overflow: 'visible', flex: 'none'}}>
      <line x1={10} y1={22} x2={50} y2={22} stroke={ACCENT} strokeWidth={7} strokeLinecap="round" />
      <line x1={10} y1={40} x2={50} y2={40} stroke={ACCENT} strokeWidth={7} strokeLinecap="round" />
      <line x1={40} y1={6} x2={20} y2={56} stroke={ACCENT} strokeWidth={7} strokeLinecap="round" />
    </svg>
  );
};

const Pin: React.FC<{t: number; at: number; size: number; fill: string}> = ({t, at, size, fill}) => {
  const drop = prog(t, at, 0.35);
  const bounce = t > at + 0.35 && t < at + 0.6 ? -Math.sin(((t - at - 0.35) / 0.25) * Math.PI) * 8 : 0;
  return (
    <svg width={size} height={size * 1.3} viewBox="0 0 40 52" style={{opacity: t >= at ? 1 : 0, overflow: 'visible',
      transform: `translateY(${lerp(-60, 0, drop) + bounce}px)`, flex: 'none'}}>
      <path d="M20 50 C20 50 4 30 4 18 A16 16 0 0 1 36 18 C36 30 20 50 20 50 Z" fill={fill} stroke={B.brown} strokeWidth={3} />
      <circle cx={20} cy={18} r={6} fill={B.cream} />
    </svg>
  );
};

const TrendIcon: React.FC<{t: number; at: number; size: number}> = ({t, at, size}) => {
  const k = prog(t, at, 0.5);
  return (
    <svg width={size} height={size} viewBox="0 0 60 60" style={{overflow: 'visible', flex: 'none', opacity: t >= at ? 1 : 0}}>
      <path d="M6 50 L6 8 M6 50 L56 50" stroke={B.gold} strokeWidth={4} strokeLinecap="round" fill="none" />
      <path d="M10 44 L22 34 L32 38 L50 16" stroke={GREEN} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" fill="none"
        strokeDasharray={70} strokeDashoffset={70 * (1 - k)} />
    </svg>
  );
};

// A struck-through icon: the red slash drawn over it after it appears.
const Struck: React.FC<{t: number; at: number; size: number; children: React.ReactNode}> = ({t, at, size, children}) => {
  const k = prog(t, at, 0.25);
  return (
    <div style={{position: 'relative', width: size, height: size * 1.1, flex: 'none'}}>
      {children}
      <svg width={size} height={size * 1.1} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
        <line x1={size * 0.05} y1={size * 1.05} x2={lerp(size * 0.05, size * 0.95, k)} y2={lerp(size * 1.05, size * 0.05, k)}
          stroke={RED} strokeWidth={7} strokeLinecap="round" opacity={t >= at ? 1 : 0} />
      </svg>
    </div>
  );
};

// A panel's height growing as its rows come in: [second, height] steps, each eased over 0.25 s.
const grow = (t: number, steps: [number, number][]) =>
  steps.slice(1).reduce((h, [at, to]) => lerp(h, to, prog(t, at, 0.25)), steps[0][1]);

const panel: React.CSSProperties = {background: B.brown, border: `3px solid ${B.mutedGold}`, borderRadius: 16,
  boxShadow: '0 14px 30px rgba(0,0,0,0.38)', padding: '22px 26px', boxSizing: 'border-box'};

// t: seconds since the piece's word.
export const FieldChips: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const [a1, n1, w1, a2, n2, w2] = (a as ChipsAside).chips ?? CHIPS_AT_S;
  const fin = prog(t, 0, CHIPS_IN_S);
  const chip = (name: string, at: number) => (
    <div style={{display: 'flex', alignItems: 'center', gap: 10, padding: '6px 14px 6px 8px', borderRadius: 10,
      background: '#5a3a22', border: `2px solid ${B.mutedGold}`, opacity: prog(t, at, 0.25),
      transform: `translateX(${lerp(-16, 0, prog(t, at, 0.25))}px)`}}>
      <span style={{...FONT.heading, fontSize: 22, color: B.brown, background: B.gold, borderRadius: 6, padding: '2px 6px'}}>Abc</span>
      <span style={{...FONT.data, fontSize: 40, lineHeight: '46px', color: B.cream}}>{name}</span>
    </div>
  );
  return (
    <div style={{position: 'absolute', left: a.cx - CHIPS_W / 2, top: a.cy - 150 + lerp(20, 0, fin), opacity: fin}}>
      <div style={{...panel, width: CHIPS_W, display: 'flex', flexDirection: 'column', gap: 12, overflow: 'hidden',
        height: grow(t, [[0, 112], [n1 - 0.1, 188], [a2 - 0.1, 262], [n2 - 0.1, 338]])}}>
        {chip('flight_date', a1)}
        <div style={{display: 'flex', alignItems: 'center', gap: 16, paddingLeft: 56, height: 64}}>
          <NotEqual t={t} at={n1} size={44} />
          <Struck t={t} at={w1 + CHIPS_STRIKE_S[0]} size={64}><TrendIcon t={t} at={w1} size={64} /></Struck>
        </div>
        {chip('dest_state', a2)}
        <div style={{display: 'flex', alignItems: 'center', gap: 16, paddingLeft: 56, height: 64}}>
          <NotEqual t={t} at={n2} size={44} />
          <Struck t={t} at={w2 + CHIPS_STRIKE_S[1]} size={64}><div style={{paddingLeft: 14}}><Pin t={t} at={w2} size={40} fill={B.gold} /></div></Struck>
        </div>
      </div>
    </div>
  );
};
