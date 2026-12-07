import React from 'react';
import {FONT, look, Panel, prog, rgba} from './kit';
import type {OpeningArtAside} from './OpeningArt';

// R447 (David, 2026-11-05: Table's opening picture, "Overlay idea - Let's go with your recommendation."): two bars of
// nearly equal height (the video's own Texas and California flights) turn into two rows of a small table, where the
// exact numbers show the difference the bars hide. Its line: "When two numbers are nearly equal, bars look about the
// same, but a table shows the difference, digit by digit."
//   bars_table  the panel pops in on its word (0.25 s, from 0.92 of its size); the bars grow from the baseline (0.15 s
//               to 0.75 s), their names under them; tableS seconds after the word, over MORPH_S, each bar reshapes into
//               its row's cell and its colour fades to the cell's, the names under the bars fade out in the first half,
//               and the header, the row names and the numbers fade in over the second half; the stage fades and
//               shrinks it out. (a.cx, a.cy: its centre; a.w, a.h: the panel; a.rows: [name, value] rows, the first
//               the tallest bar; a.tableS)
// stage.py's BARS_MORPH_S is MORPH_S (art_min_s: the motion's end, T7's read and the exit).
const L = look('dark');
const GOLD = L.heading, CREAM = L.body;
const CELL = '#5b4130';                // GlanceTable's cell, the body colour at 0.13 over the panel (#432613), solid
const BAR = '#9FDEF1';                 // the flights data bar's light blue (the manual's Completed Results, as the take's)
// Sized for the room left of the full-frame avatar (about 500 px inside title-safe, as round 1's term card): 42 px names
// and numbers ("California" about 180 px, "4,047,320" 227 px), larger than GlanceTable's accepted 28 px
const PAD = 20, INSET = 14, BAR_W = 110, BAR_MAX_H = 200, NAME_PX = 42, HEAD_PX = 36, DATA_PX = 42;
const HEAD_H = 48, ROW_H = 80, ROW_GAP = 10, MORPH_S = 0.5;
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
const num = (v: string) => parseFloat(v.replace(/,/g, ''));
const mix = (a: string, b: string, p: number) => {     // two #rrggbb colours, p of the way from a to b
  const c = (h: string, i: number) => parseInt(h.slice(1 + 2 * i, 3 + 2 * i), 16);
  return `rgb(${[0, 1, 2].map((i) => Math.round(lerp(c(a, i), c(b, i), p))).join(',')})`;
};

export const BarsTable: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const rows = (a.rows ?? []) as [string, string][];
  const w = a.w as number, h = a.h as number;
  const tableS = a.tableS ?? 0;
  const pin = prog(t, 0, 0.25), grow = prog(t, 0.15, 0.6);
  const m = prog(t, tableS, MORPH_S);                  // the bars into rows
  const namesOut = 1 - prog(t, tableS, MORPH_S / 2), tableIn = prog(t, tableS + MORPH_S / 2, MORPH_S / 2);
  const max = Math.max(...rows.map(([, v]) => num(v)));
  const base = h - PAD - NAME_PX - 18;                  // the bars' baseline, their names under it
  const barX = (i: number) => w * ((i + 1) / (rows.length + 1));   // each bar's centre
  const tableTop = (h - (HEAD_H + rows.length * ROW_H + (rows.length - 1) * ROW_GAP)) / 2;
  const rowY = (i: number) => tableTop + HEAD_H + i * (ROW_H + ROW_GAP);
  return (
    <div style={{position: 'absolute', left: a.cx - w / 2, top: a.cy - h / 2, width: w, height: h, opacity: pin,
      transform: `scale(${lerp(0.92, 1, pin)})`}}>
      <Panel variant="dark" style={{position: 'absolute', inset: 0, padding: 0}}><div /></Panel>
      {rows.map(([name, v], i) => {
        const bh = BAR_MAX_H * (num(v) / max) * grow;
        const x = lerp(barX(i) - BAR_W / 2, PAD, m), y = lerp(base - bh, rowY(i), m);
        const bw = lerp(BAR_W, w - 2 * PAD, m), hh = lerp(bh, ROW_H, m);
        return (
          <React.Fragment key={name}>
            <div style={{position: 'absolute', left: x, top: y, width: bw, height: hh, borderRadius: lerp(4, 8, m),
              background: mix(BAR, CELL, m),
              border: m > 0 ? `1px solid ${rgba(GOLD, 0.35 * m)}` : 'none', boxSizing: 'border-box'}} />
            <div style={{position: 'absolute', left: barX(i) - 160, top: base + 10, width: 320, textAlign: 'center',
              color: CREAM, ...FONT.body, fontSize: NAME_PX, lineHeight: `${NAME_PX + 6}px`, opacity: namesOut * grow,
              whiteSpace: 'nowrap'}}>{name}</div>
            <div style={{position: 'absolute', left: PAD + INSET, top: rowY(i), height: ROW_H, display: 'flex',
              alignItems: 'center', color: CREAM, ...FONT.body, fontSize: NAME_PX, opacity: tableIn,
              whiteSpace: 'nowrap'}}>{name}</div>
            <div style={{position: 'absolute', right: PAD + INSET, top: rowY(i), height: ROW_H, display: 'flex',
              alignItems: 'center', color: CREAM, ...FONT.data, fontSize: DATA_PX, opacity: tableIn,
              transform: `translateX(${(1 - tableIn) * 24}px)`, whiteSpace: 'nowrap'}}>{v}</div>
          </React.Fragment>
        );
      })}
      <div style={{position: 'absolute', left: PAD + INSET, right: PAD + INSET, top: tableTop, height: HEAD_H, display: 'flex',
        alignItems: 'center', justifyContent: 'space-between', color: GOLD, ...FONT.heading, fontSize: HEAD_PX,
        opacity: tableIn}}>
        <span>State</span><span>Flights</span>
      </div>
    </div>
  );
};
