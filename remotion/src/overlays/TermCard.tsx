import React from 'react';
import {FONT, LAYOUT, lh, look, MOTION, Panel, prog, SIZE} from './kit';
import type {OpeningArtAside} from './OpeningArt';

// R406 (David, 2026-11-03, Conditional Formatting: Background round 1, 00:10: "some sort of definition of
// pre-attentive could pop up there in the beginning ... that would keep the one-two punch"): the body's term chip
// (TermChip.tsx's look: the term in its chip, the meaning under it, the dark panel) as an opening pop-up on the term's
// word, beside the avatar, so the term the body defines later is seen twice.
//   term_card  stacked as TermChip wraps (the term, then the meaning), and fitted: the panel is a.w wide, the steps
//              entry's width measured from its text (R409: no empty third of a panel), its meaning wrapping inside
//              it; centred in a.w x a.h at (a.cx, a.cy). TermChip's way in (0.3 s fade, a 20 px rise); the stage's
//              fade and shrink out. (a.term, a.meaning, a.data: Courier New for a term that is data, R143; a.w; a.h,
//              the panel's height as stage.aside_item measured it, pipeline.edit.textfit)
export const TermCard: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const v = a.variant ?? 'dark';                  // the aside's variant (Fable's L3), dark as the body's chips
  const L = look(v);
  const {inS, risePx} = MOTION.composition.termChip;
  const p = prog(t, 0, inS);
  const chip = LAYOUT.chip;
  const w = a.w as number, h = a.h as number;
  return (
    <div style={{position: 'absolute', left: a.cx - w / 2, top: a.cy - h / 2, width: w, height: h, display: 'flex',
      alignItems: 'center', justifyContent: 'center', opacity: p, transform: `translateY(${(1 - p) * risePx}px)`}}>
      <Panel variant={v} style={{display: 'flex', flexDirection: 'column', alignItems: 'flex-start', rowGap: 10,
        padding: '14px 32px 14px 16px', width: w}}>
        <div style={{...(a.data ? FONT.data : FONT.heading), fontSize: SIZE.label, lineHeight: lh(SIZE.label), background: L.chip,
          color: L.chipText, borderRadius: chip.radiusPx, padding: `${chip.padPx[0]}px ${chip.padPx[1] + 4}px`}}>
          {a.term}
        </div>
        <div style={{...FONT.body, fontSize: SIZE.body, lineHeight: lh(SIZE.body), color: L.body}}>
          {a.meaning}
        </div>
      </Panel>
    </div>
  );
};
