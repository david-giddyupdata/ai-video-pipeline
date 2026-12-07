import React from 'react';
import {ACCENT, Box, Edge, exitLeft, FONT, look, MOTION, Panel, Placed, PreviewProps, PreviewStage, prog,
  rgba, SIZE, useEditTime, Variant, lh} from './kit';
import {TABLER} from './vendor/tabler/icons';

// DataWipe (David's pick, 2026-10-27: "A before-and-after wipe from raw rows to the clean dataset"): a few rows of the
// data as they arrived, every value text, then an orange line sweeps across left to right and leaves the same rows
// typed behind it, at the end of a video's data preparation. Laid out as the data preparation page's preview lays
// them out (G21): the columns in the screen's order, each headed by its name and its type with Quick Sight's own
// glyphs (a tag for String, a calendar for Date, # for a number); text and dates sit left, numbers right.
//   before  a String value in quotes (the way the overlays already write text, "02/27/2021"), in the muted colour,
//           its type "String"
//   after   the same row clean: dates and numbers bare, numbers right-aligned, in the body colour; the new type's
//           glyph in the heading colour. A column that stays String keeps its quotes, so only what changed looks changed
// One panel at full size from its entrance (G17), the rows already in it; the sweep (wipe_at, its word, R80) runs
// wipe_s (0.9 s) on the house curve (R131), never sooner than before_min_s (1.0 s) after the panel, so the raw rows
// are seen first. The line is the accent (R51: a shape, never text, G9). Data in Courier New (R143) at 52 px, types in
// the body face at 56, glyphs 64 px with 4 px+ strokes (G3). 0.5 s in with the 20 px rise, exit_s (0.5 s) out.
// Variant (R140); placement a box in frame px (the panel is centred in it) or an edge of title-safe (default: top).

export type WipeType = 'String' | 'Date' | 'Decimal' | 'Integer';
export type WipeColumn = {name: string; before: WipeType; after: WipeType};
export type WipeRow = {before: string[]; after: string[]};
export type DataWipeLayer = {id: string; step?: string; layout: 'data_wipe'; t0: number; t1: number;
  variant: Variant; columns: WipeColumn[]; rows: WipeRow[]; wipe_at?: number; wipe_s?: number;
  before_min_s?: number; exit_s?: number; box?: Box; edge?: Edge};

const DATA_PX = SIZE.dataSmall;            // 52: values and column names
const TYPE_PX = SIZE.body;                 // 56: the type names
const ICON_PX = 64;                        // G3's smallest icon
const CHAR_PX = 0.6 * DATA_PX;             // Courier New's advance (31.2 px a character at 52 px)
const TYPE_W: Record<WipeType, number> = {String: 147, Date: 115, Decimal: 199, Integer: 176};   // Segoe UI at 56
const COL_GAP = 48;
const ROW_H = 68;
const NAME_H = 62;
const TYPE_H = ICON_PX + 6;
const RULE_PX = 2;
const BAR_PX = 6;
const PAD = {top: 24, side: 40, bottom: 22};
const WIPE_S = 0.9;                       // pipeline/edit/checks.py WIPE_S, BEFORE_MIN_S: when the typed rows are whole
const BEFORE_MIN_S = 1.0;
const BAR_IN_S = 0.15;                    // the line fades in as the sweep starts and out as it ends (G19)
const BAR_OUT_S = 0.2;
const HASH: readonly string[] = ['M5 9h15', 'M4 15h15', 'M10.5 4l-2 16', 'M16.5 4l-2 16'];   // Quick Sight's number sign, 24 x 24

// A quoted value hangs its opening quote a little into the gutter: Courier New's quote starts 6 px into its cell at
// 52 px, the column names' first letters 0 to 4 px, so the column's left edges line up within 2 px (G12, R187)
const QUOTE_HANG = Math.round(0.077 * DATA_PX);
const isNumber = (t: WipeType) => t === 'Decimal' || t === 'Integer';

// A type outside the four, or a row of the wrong length, stops the render with its name (the props come from an
// exercise's make_overlays.py with no schema; pipeline/edit/plan.py checks the same before planning)
const guard = (o: DataWipeLayer) => {
  for (const c of o.columns) {
    for (const t of [c.before, c.after]) {
      if (!Object.prototype.hasOwnProperty.call(TYPE_W, t)) {
        throw new Error(`DataWipe ${o.id}: column ${c.name} has the type "${t}"; only String, Date, Decimal, Integer`);
      }
    }
  }
  o.rows.forEach((r, j) => {
    if (r.before.length !== o.columns.length || r.after.length !== o.columns.length) {
      throw new Error(`DataWipe ${o.id}: row ${j + 1} has ${r.before.length} before and ${r.after.length} after values `
        + `for ${o.columns.length} columns`);
    }
  });
};
const shown = (v: string, t: WipeType) => (t === 'String' ? `"${v}"` : v);
const iconOf = (t: WipeType): readonly string[] => (t === 'String' ? TABLER.tag : t === 'Date' ? TABLER.calendar : HASH);

const widths = (o: DataWipeLayer) => o.columns.map((c, i) => Math.ceil(Math.max(
  c.name.length * CHAR_PX,
  ICON_PX + 12 + Math.max(TYPE_W[c.before], TYPE_W[c.after]) * TYPE_PX / 56,
  ...o.rows.map((r) => shown(r.before[i] ?? '', c.before).length * CHAR_PX),
  ...o.rows.map((r) => shown(r.after[i] ?? '', c.after).length * CHAR_PX),
)));

const TypeTag: React.FC<{t: WipeType; colour: string; ink: string}> = ({t, colour, ink}) => (
  <div style={{display: 'flex', alignItems: 'center', gap: 12, height: TYPE_H}}>
    <svg width={ICON_PX} height={ICON_PX} viewBox="0 0 24 24" style={{flex: 'none'}}>
      {iconOf(t).map((d, i) => <path key={i} d={d} fill="none" stroke={colour} strokeWidth={1.6}
        strokeLinecap="round" strokeLinejoin="round" />)}
    </svg>
    <div style={{...FONT.body, fontSize: TYPE_PX, lineHeight: `${TYPE_H}px`, color: ink, whiteSpace: 'nowrap'}}>{t}</div>
  </div>
);

// One state of the table, drawn at the table's full size (both states share it, so the sweep only uncovers)
const Table: React.FC<{o: DataWipeLayer; state: 'before' | 'after'; cols: number[]}> = ({o, state, cols}) => {
  const L = look(o.variant);
  const raw = state === 'before';
  const ink = raw ? L.muted : L.body;
  return (
    <div>
      <div style={{display: 'flex', gap: COL_GAP}}>
        {o.columns.map((c, i) => (
          <div key={i} style={{width: cols[i]}}>
            <div style={{...FONT.data, fontSize: DATA_PX, lineHeight: `${NAME_H}px`, color: L.heading,
              whiteSpace: 'pre'}}>{c.name}</div>
            <TypeTag t={c[state]} colour={raw ? L.muted : L.heading} ink={raw ? L.muted : L.body} />
          </div>
        ))}
      </div>
      <div style={{height: RULE_PX, background: L.rule, margin: '8px 0 0'}} />
      {o.rows.map((r, j) => (
        <div key={j} style={{display: 'flex', gap: COL_GAP, height: ROW_H, alignItems: 'center', boxSizing: 'border-box',
          borderBottom: j < o.rows.length - 1 ? `${RULE_PX}px solid ${rgba(L.rule, 0.35)}` : 'none'}}>
          {o.columns.map((c, i) => (
            <div key={i} style={{width: cols[i], ...FONT.data, fontSize: DATA_PX, lineHeight: lh(DATA_PX), color: ink,
              whiteSpace: 'pre', textAlign: isNumber(c[state]) ? 'right' : 'left',
              marginLeft: c[state] === 'String' ? -QUOTE_HANG : 0, marginRight: c[state] === 'String' ? QUOTE_HANG : 0}}>
              {shown(r[state][i] ?? '', c[state])}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
};

export const DataWipe: React.FC<{o: DataWipeLayer}> = ({o}) => {
  guard(o);
  const {t, fps} = useEditTime(o.t0);
  const p = prog(t, o.t0, MOTION.baseS);
  const out = exitLeft(t, o.t1, o.exit_s ?? 0.5, fps);
  const cols = widths(o);
  const W = cols.reduce((a, b) => a + b, 0) + COL_GAP * (cols.length - 1);
  const H = NAME_H + TYPE_H + 8 + RULE_PX + ROW_H * o.rows.length;   // rows border-box: their rules inside ROW_H
  const start = Math.max(o.wipe_at ?? o.t0 + BEFORE_MIN_S, o.t0 + (o.before_min_s ?? BEFORE_MIN_S));
  const wipeS = o.wipe_s ?? WIPE_S;
  const w = prog(t, start, wipeS);
  const x = w * W;
  const bar = Math.min(prog(t, start, BAR_IN_S), 1 - prog(t, start + wipeS, BAR_OUT_S));
  return (
    <Placed box={o.box} edge={o.edge} fallback="top">
      <div style={{opacity: p * out, transform: `translateY(${(1 - p) * MOTION.risePx}px)`}}>
        <Panel variant={o.variant} style={{padding: `${PAD.top}px ${PAD.side}px ${PAD.bottom}px`}}>
          <div style={{position: 'relative', width: W, height: H}}>
            <div style={{position: 'absolute', inset: 0, clipPath: `inset(0 0 0 ${x}px)`}}>
              <Table o={o} state="before" cols={cols} />
            </div>
            <div style={{position: 'absolute', inset: 0, clipPath: `inset(0 ${W - x}px 0 0)`}}>
              <Table o={o} state="after" cols={cols} />
            </div>
            <div style={{position: 'absolute', top: -PAD.top / 2, bottom: -PAD.bottom / 2, left: x - BAR_PX / 2,
              width: BAR_PX, borderRadius: BAR_PX / 2, background: ACCENT, opacity: bar}} />
          </div>
        </Panel>
      </div>
    </Placed>
  );
};

export type DataWipeProps = PreviewProps<DataWipeLayer>;

// Athena (p2.42, "...and each column shows its new type"): three Texas rows as the preview showed them before and
// after (Data prep, 00:04:21 and 00:09:11 of the reviewed final), in the screen's column order
export const DATA_WIPE_SAMPLE: DataWipeProps = {durationInFrames: 180, fps: 30, width: 1920, height: 1080, still: '',
  layer: {id: 'wipe-athena', layout: 'data_wipe', t0: 0.5, t1: 5.6, variant: 'dark', wipe_at: 2.0,
    columns: [{name: 'flight_date', before: 'String', after: 'Date'}, {name: 'iata', before: 'String', after: 'String'},
      {name: 'arr_delay', before: 'String', after: 'Decimal'}, {name: 'cancelled', before: 'String', after: 'Integer'}],
    rows: [{before: ['02/27/2021', 'ELP', '12.0', '0'], after: ['2021-02-27', 'ELP', '12.0', '0']},
      {before: ['02/27/2021', 'IAH', '-1.5', '0'], after: ['2021-02-27', 'IAH', '-1.5', '0']},
      {before: ['02/28/2021', 'ELP', '-9.0', '1'], after: ['2021-02-28', 'ELP', '-9.0', '1']}],
    box: {x: 96, y: 54, w: 1728, h: 416}}};

export const DataWipePreview: React.FC<DataWipeProps> = ({still, layer}) => (
  <PreviewStage still={still} t0={layer.t0} t1={layer.t1}><DataWipe o={layer} /></PreviewStage>
);
