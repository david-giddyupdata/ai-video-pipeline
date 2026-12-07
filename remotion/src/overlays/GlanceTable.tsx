import React from 'react';
import {FONT, look, Panel, prog, rgba} from './kit';
import type {OpeningArtAside} from './OpeningArt';

// R414 (David, 2026-11-04: Conditional Formatting: Background's opening picture is idea 1, "...IDEA_1_glance_r1.mp4 is the
// one I want."): the dark panel with the video's own pivot table, its cells of 0 or less filling blue one after another
// with a short glow. Ported from research/overlay_build/qs1dcfbg/brainstorm_r1/remotion/Ideas.tsx (Frame, Table, Glance),
// whose times were the idea video's own; here they are seconds from the piece's word.
//   glance_table  the panel pops in on its word (0.25 s, from 0.92 of its size); fillS seconds later each cell of 0 or less
//                 fills blue in turn, 0.06 s apart, each with a 0.5 s glow; the stage fades and shrinks it out. (a.cx, a.cy:
//                 its centre; a.w, a.h: the panel; a.years: the column heads; a.table: [row name, [values]] rows; a.fillS)
//   a.mark 'check' (Conditional Formatting: Icon, R427, 2026-11-04): the cells keep their plain background and a blue check
//                 pops in left of each value of 0 or less instead (the same order, stagger and glow), as Quick Sight's icon
//                 rule draws it; drawn as an SVG path, so no font needs the glyph. Without it, the blue fill above.
//   R431 (David on Icon's round 1, 2026-11-04: "Bigger blue checkmarks"): the check is drawn 30 px wide, 24 px tall (it was
//                 a 22 px box, about 18 px of mark); to make room, check mode narrows the label column to 70 px and widens
//                 each cell to 120 px, so its panel needs w = 616 for four years (stage.py's glance_check_w stops a narrower
//                 one, and a row name over 4 characters). Fill mode keeps its sizes, so Background's table is unchanged.
//                 The margin is thin: at the glow's peak (scale 1.15) the mark ends about 1 px short of a 5-character
//                 value's box, so a bigger CHECK_W, glow or value font needs a wider CHECK_CELL_W (Fable's L3).
const L = look('dark');
const GOLD = L.heading, CREAM = L.body;
const BLUE = '#0251D3';                               // the manual's blue, sampled from its Completed Results (the idea's)
const LABEL_W = 92, CELL_W = 108, HEAD_H = 50, ROW_H = 70, PAD = 24, STAGGER_S = 0.06, FILL_S = 0.2, GLOW_S = 0.5;
const CHECK_LABEL_W = 70, CHECK_CELL_W = 126;         // R431: check mode's columns ("ADK" at 28 px is 50 px wide)
const cellY = (r: number) => PAD + HEAD_H + r * ROW_H;
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
const isBlue = (v: string) => parseFloat(v) <= 0;
const CHECK = '#6FA8FF';                              // the manual's blue lightened, to read on the dark panel
const CHECK_W = 30, CHECK_H = 24, CHECK_LEFT = 6;     // R431: the mark's drawn size and its place from the cell's left edge
const CheckMark: React.FC<{p: number; s: number}> = ({p, s}) => (   // the viewBox hugs the stroke, so CHECK_W is all mark
  <svg width={CHECK_W} height={CHECK_H} viewBox="1.6 4.2 20.8 16.6" style={{opacity: p,
    transform: `scale(${lerp(0.4, 1, p) * (1 + 0.15 * s)})`, overflow: 'visible',
    filter: s > 0 ? `drop-shadow(0 0 ${8 * s}px ${rgba(CHECK, 0.9 * s)})` : 'none', flex: 'none'}}>   {/* Fable's L6: its alpha with s */}
    <path d="M3.5 12.5 L9.5 18.5 L20.5 6" fill="none" stroke={CHECK} strokeWidth={3.2} strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

export const GlanceTable: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const years = a.years ?? [];
  const table = a.table ?? [];
  const fillS = a.fillS ?? 0;
  const check = a.mark === 'check';
  const labelW = check ? CHECK_LABEL_W : LABEL_W, cellW = check ? CHECK_CELL_W : CELL_W;
  const cellX = (c: number) => PAD + labelW + c * cellW;
  const hot = table.flatMap(([, vs], r) => vs.map((v, c) => (isBlue(v) ? [r, c] : null)).filter(Boolean)) as [number, number][];
  const order = (r: number, c: number) => hot.findIndex(([x, y]) => x === r && y === c);
  const fill = (r: number, c: number) => {
    const k = order(r, c);
    return k < 0 ? 0 : prog(t, fillS + k * STAGGER_S, FILL_S);
  };
  const glow = (r: number, c: number) => {
    const k = order(r, c);
    const s = t - (fillS + k * STAGGER_S);
    return k < 0 || s < 0 || s >= GLOW_S ? 0 : Math.max(0, Math.sin((s / GLOW_S) * Math.PI));   // exactly 0 after (Fable's L3)
  };
  const w = a.w as number, h = a.h as number;
  const pin = prog(t, 0, 0.25);
  return (
    <div style={{position: 'absolute', left: a.cx - w / 2, top: a.cy - h / 2, width: w, height: h, opacity: pin,
      transform: `scale(${lerp(0.92, 1, pin)})`}}>
      <Panel variant="dark" style={{position: 'absolute', inset: 0, padding: 0}}><div /></Panel>
      {years.map((y, c) => (
        <div key={y} style={{position: 'absolute', left: cellX(c), top: PAD, width: cellW - 6, height: HEAD_H, display: 'flex',
          alignItems: 'center', justifyContent: 'flex-end', color: GOLD, ...FONT.data, fontSize: 28}}>{y}</div>
      ))}
      {table.map(([name, vs], r) => (
        <React.Fragment key={name}>
          <div style={{position: 'absolute', left: PAD, top: cellY(r), width: labelW, height: ROW_H - 6, display: 'flex',
            alignItems: 'center', color: GOLD, ...FONT.data, fontSize: 28}}>{name}</div>
          {vs.map((v, c) => {
            const f = fill(r, c), s = glow(r, c);
            if (check) {                      // the check sits at the cell's left edge, the value right-aligned at 24 px, so
              return (                        // the widest value ("-0.03", 72 px) and its check fit the 120 px cell (round 2's
                <div key={c} style={{position: 'absolute', left: cellX(c), top: cellY(r), width: cellW - 6, height: ROW_H - 6,
                  borderRadius: 6, background: rgba(CREAM, 0.13), border: `1px solid ${rgba(GOLD, 0.35)}`, display: 'flex',
                  alignItems: 'center', justifyContent: 'flex-end', paddingRight: 7, boxSizing: 'border-box', color: CREAM,   // Fable's L2
                  ...FONT.data, fontSize: 24}}>
                  {isBlue(v) ? <div style={{position: 'absolute', left: CHECK_LEFT, top: (ROW_H - 6 - 2 - CHECK_H) / 2 - 2,   // Fable's L1, L2;
                    // 2 px above the cell's middle, so the mark centres on the digits rather than dipping below them (R431's stills)
                    width: CHECK_W, height: CHECK_H, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
                    <CheckMark p={f} s={s} /></div> : null}
                  {v}
                </div>                        // frames: at 28 px with the check in the flow, "-0.03" spilled out of its cell)
              );
            }
            return (
              <div key={c} style={{position: 'absolute', left: cellX(c), top: cellY(r), width: CELL_W - 6, height: ROW_H - 6,
                borderRadius: 6, background: f > 0 ? rgba(BLUE, f) : rgba(CREAM, 0.13), border: `1px solid ${rgba(GOLD, 0.35)}`,
                transform: `scale(${1 + 0.1 * s})`, boxShadow: s > 0 ? `0 0 ${18 * s}px ${rgba(BLUE, 0.9 * s)}` : 'none',
                display: 'flex', alignItems: 'center', justifyContent: 'flex-end', paddingRight: 10, boxSizing: 'border-box',
                color: CREAM, ...FONT.data, fontSize: 28}}>{v}</div>
            );
          })}
        </React.Fragment>
      ))}
    </div>
  );
};
