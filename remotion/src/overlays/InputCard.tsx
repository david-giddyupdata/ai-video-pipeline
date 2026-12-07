import React from 'react';
import {ACCENT, Box, Edge, exitLeft, FONT, look, MOTION, Panel, Placed, PreviewProps, PreviewStage, prog, rgba, SIZE,
  useEditTime, Variant, lh} from './kit';
import {PieceItem} from './pieces';

// InputCard (R525, G33, W39; the batch of 2026-11-07): the first time a step needs a mouse button other than the
// plain left click, or a modifier key, a small card shows it and flashes gently. Two kinds, drawn here in SVG and CSS
// (no bought or generated art):
//   mouse  a mouse with one button lit (o.button: right, left or middle), beside its label ("Use the right mouse
//          button") and an optional smaller line (o.sub: "Mac: Option + drag")
//   keys   key caps side by side, the Windows key and its Mac equivalent (o.keys: [{label: 'Ctrl', os: 'Windows'},
//          {label: 'Command', os: 'Mac'}]; a Mac key named Command, Option, Control or Shift gets its glyph), over the
//          label ("Ctrl/Command + drag")
// The flash is soft (STYLE.md: no harsh motion): the lit part rests at a low glow, swells to full and eases back,
// o.pulses times (2 or 3, default 3) of o.pulse_s each (default 0.8 s, sin^2, so it never snaps on or off and never
// goes dark), then stays fully lit until the card leaves. The card fades in with the house rise (0.5 s) on its word
// and fades out at t1 (0.3 s). The text never wraps by itself: break it with "\n" (balanced lines, G31). The layer's
// exit_s should be 0.3, the card's own fade out (overlay JSON: "exit_s": 0.3).
// Placement: a box in frame px (the card is centred in it) or an edge of title-safe (right by default).

export type InputKey = {label: string; os?: string};
export type InputCardLayer = {id: string; step?: string; layout: 'input_card'; t0: number; t1: number;
  variant: Variant; items?: PieceItem[]; device: 'mouse' | 'keys'; button?: 'right' | 'left' | 'middle';
  keys?: InputKey[]; text: string; sub?: string; pulses?: number; pulse_s?: number; box?: Box; edge?: Edge};

const IN_S = MOTION.baseS;          // the house fade in, with its rise
const OUT_S = 0.3;
const REST = 0.4;                   // the lit part's glow between pulses (never dark)
const MAC_GLYPH: Record<string, string> = {command: '⌘', option: '⌥', control: '⌃', shift: '⇧'};
const KEY_H = 96;                   // a key cap's height (R161: its label at 56 px)

// The lit level 0..1 at time t: REST until the pulses start, n swells of sin^2 back to REST, the last one held at full.
export const litLevel = (t: number, start: number, n: number, period: number) => {
  if (t < start) return REST * prog(t, start - IN_S, IN_S);
  const k = (t - start) / period;
  if (k >= n - 0.5) return 1;                       // the last swell stays at its peak
  const s = Math.sin(Math.PI * (k - Math.floor(k)));
  return REST + (1 - REST) * s * s;
};

const Mouse: React.FC<{button: 'right' | 'left' | 'middle'; lit: number; variant: Variant}> = ({button, lit, variant}) => {
  const L = look(variant);
  const body = L.body, line = L.panel;
  const glow = Math.max(0, (lit - REST) / (1 - REST));
  const fill = (b: string) => (b === button ? rgba(ACCENT, 0.35 + 0.65 * lit) : 'none');
  return (
    <svg width={118} height={176} viewBox="0 0 120 180" style={{flex: 'none', overflow: 'visible',
      filter: `drop-shadow(0 0 ${6 + 16 * glow}px ${rgba(ACCENT, 0.25 + 0.55 * glow)})`}}>
      <defs><clipPath id="input-card-mouse"><rect x={8} y={6} width={104} height={168} rx={52} /></clipPath></defs>
      <rect x={8} y={6} width={104} height={168} rx={52} fill={body} />
      <g clipPath="url(#input-card-mouse)">
        <rect x={0} y={0} width={60} height={72} fill={fill('left')} />
        <rect x={60} y={0} width={60} height={72} fill={fill('right')} />
      </g>
      <line x1={60} y1={6} x2={60} y2={72} stroke={line} strokeWidth={4} />
      <line x1={8} y1={72} x2={112} y2={72} stroke={line} strokeWidth={4} />
      <rect x={51} y={22} width={18} height={32} rx={9} fill={button === 'middle' ? rgba(ACCENT, 0.35 + 0.65 * lit) : body}
        stroke={line} strokeWidth={4} />
      <rect x={8} y={6} width={104} height={168} rx={52} fill="none" stroke={line} strokeWidth={4} />
    </svg>
  );
};

const KeyCap: React.FC<{k: InputKey; lit: number; variant: Variant}> = ({k, lit, variant}) => {
  const L = look(variant);
  const glow = Math.max(0, (lit - REST) / (1 - REST));
  const glyph = /mac/i.test(k.os ?? '') ? MAC_GLYPH[k.label.trim().toLowerCase()] : undefined;
  return (
    <div style={{display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6, flex: 'none'}}>
      <div style={{height: KEY_H, minWidth: KEY_H * 1.5, boxSizing: 'border-box', padding: '0 22px', display: 'flex',
        alignItems: 'center', justifyContent: 'center', gap: 10, background: L.body, color: L.panel,
        borderRadius: 14, border: `4px solid ${rgba(ACCENT, 0.35 + 0.65 * lit)}`,
        boxShadow: `0 6px 0 ${rgba(L.muted, 1)}, 0 0 ${6 + 18 * glow}px ${rgba(ACCENT, 0.2 + 0.6 * glow)}`,
        ...FONT.heading, fontSize: SIZE.label, lineHeight: lh(SIZE.label), whiteSpace: 'nowrap'}}>
        {glyph && <span style={{...FONT.body, fontWeight: 400}}>{glyph}</span>}
        <span>{k.label}</span>
      </div>
      {k.os && (
        <div style={{...FONT.body, fontSize: 48, lineHeight: lh(48), color: L.body, whiteSpace: 'nowrap'}}>{k.os}</div>   // R179 (07-A FM07, 2026-11-14): muted (#d0b68b) is 7.05:1 on the bare panel but 6.73:1 where the key's glow tints it (#492812); body, as o.sub's line, 12.2:1
      )}
    </div>
  );
};

export const InputCard: React.FC<{o: InputCardLayer}> = ({o}) => {
  const {t, fps} = useEditTime(o.t0);
  const L = look(o.variant);
  const n = Math.max(1, Math.min(3, Math.round(o.pulses ?? 3)));
  const period = o.pulse_s ?? 0.8;
  const p = prog(t, o.t0, IN_S);
  const lit = litLevel(t, o.t0 + IN_S, n, period);
  const label = (
    <div style={{display: 'flex', flexDirection: 'column', gap: 6}}>
      <div style={{...FONT.heading, fontSize: SIZE.label, lineHeight: lh(SIZE.label), color: L.heading,
        whiteSpace: 'pre'}}>{o.text}</div>
      {o.sub && <div style={{...FONT.body, fontSize: 48, lineHeight: lh(48), color: L.body, whiteSpace: 'pre'}}>
        {o.sub}</div>}
    </div>
  );
  const keys = o.keys ?? [{label: 'Ctrl', os: 'Windows'}, {label: 'Command', os: 'Mac'}];
  return (
    <Placed box={o.box} edge={o.edge} fallback="right">
      <div style={{opacity: p * exitLeft(t, o.t1, OUT_S, fps), transform: `translateY(${(1 - p) * MOTION.risePx}px)`,
        maxWidth: '100%'}}>
        <Panel variant={o.variant} style={{padding: '24px 36px'}}>
          {o.device === 'mouse' ? (
            <div style={{display: 'flex', alignItems: 'center', gap: 32}}>
              <Mouse button={o.button ?? 'right'} lit={lit} variant={o.variant} />
              {label}
            </div>
          ) : (
            <div style={{display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 22}}>
              <div style={{display: 'flex', alignItems: 'flex-start', gap: 22}}>
                {keys.map((k, i) => (
                  <React.Fragment key={i}>
                    {i > 0 && <div style={{...FONT.heading, fontSize: SIZE.heading, lineHeight: `${KEY_H}px`,
                      color: L.muted}}>/</div>}
                    <KeyCap k={k} lit={lit} variant={o.variant} />
                  </React.Fragment>
                ))}
              </div>
              <div style={{textAlign: 'center'}}>{label}</div>
            </div>
          )}
        </Panel>
      </div>
    </Placed>
  );
};

export type InputCardProps = PreviewProps<InputCardLayer>;

// 02-C's right-button drag (01:24): the mouse card, the right button lit, three soft pulses.
export const INPUT_CARD_SAMPLE: InputCardProps = {durationInFrames: 150, fps: 30, width: 1920, height: 1080, still: '',
  layer: {id: 'input-right-drag', layout: 'input_card', t0: 0.3, t1: 4.8, variant: 'dark', device: 'mouse',
    button: 'right', text: 'Use the right\nmouse button', sub: 'Mac: Option + drag', edge: 'right'}};

export const InputCardPreview: React.FC<InputCardProps> = ({still, layer}) => (
  <PreviewStage still={still} t0={layer.t0} t1={layer.t1}><InputCard o={layer} /></PreviewStage>
);
