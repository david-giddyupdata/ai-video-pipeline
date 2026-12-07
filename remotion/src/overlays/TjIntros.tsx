import React from 'react';
import {Img, staticFile} from 'remotion';
import {CHIPS_IN_S} from './FieldChips';
import {FONT, prog, TOKENS} from './kit';
import type {OpeningArtAside} from './OpeningArt';

// R490: Tableau Journey 1's four intro pieces, David's picks of research/overlay_build/tj1_intros' previews (2026-11-06),
// ported from their preview compositions (A/remotion/A1Preview.tsx, B/remotion/TjBarIntroPreview.tsx,
// C/remotion/MapIntroPreview.tsx, D/remotion/DashIntroPreview.tsx), without the final's layers they were previewed on
// and without their own exits (OpeningArt's way out: a fade and a small shrink). Each is a function of t, the seconds
// since the piece's start (its word less its lead_s), and of a.beats: its moments in seconds from that start, each on
// its own word (stage.BEAT_PIECES, beats_on). Every other time inside a piece is its preview's, measured from these
// beats. Places are the previews' own on the frame, moved by (a.cx, a.cy) less the piece's own centre (OPENING_ART's
// cx, cy). Files: a.files' folders of Blender frames (the motion library's tj1_intro_*), named <name>_f001.png on.
//   tj_connect_sources  A1. beats: [click, rise, file, database, server]
//   tj_bar_pills        B1. t0 the green pill; beats: [blue pill, snap]
//   tj_map_chip         C2. t0 the chip; beats: [pin lands]; a.name the field, a.tag the role's tag
//   tj_dash_snap        D2D1. t0 the sheets' flight; beats: [lock, click, filter, explore]

const FPS = 30;
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
const pad3 = (n: number) => String(n).padStart(3, '0');
const frame = (dir: string, name: string, n: number) => staticFile(`${dir}/${name}_f${pad3(n)}.png`);
const SHADOW = 'drop-shadow(0 10px 14px rgba(0,0,0,0.42))';
const B = TOKENS.color.brand;
const ACC = TOKENS.color.accent;
const WELL = TOKENS.color.variant.dark.well;

// the piece moved by its steps "place" (the previews drew at these centres)
const Placed: React.FC<{a: OpeningArtAside; cx0: number; cy0: number; children: React.ReactNode}> = ({a, cx0, cy0, children}) => (
  <div style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080,
    transform: `translate(${a.cx - cx0}px, ${a.cy - cy0}px)`}}>
    {children}
  </div>
);
const beat = (a: OpeningArtAside, j: number) => (a.beats ?? [])[j] ?? 0;

// ---------------------------------------------------------------------------------------------------- A1: the plug
const A1 = {
  plug: {contactFrame: 22, frames: 165, w: 800, h: 560, contact: [573.3, 235.3] as [number, number],
    plateBottom: [612.0, 385.3] as [number, number], inS: 0.3, cx0: 386, cy0: 395, s0: 0.8, cx1: 312, cy1: 210, s1: 0.55,
    riseS: 0.55},
  sheet: {frames: 96, cx: 212, cy: 545, size: 315, lineTo: [214, 427] as [number, number]},
  db: {cx: 418, cy: 545, h: 200, lineTo: [418, 455] as [number, number]},
  server: {frames: 40, cx: 605, cy: 545, size: 370, lineTo: [607, 428] as [number, number]},
  cx: 396, cy: 382,
};
const CYAN = '#3ffbe2', CORE = '#eafffb';
const backOut = (x: number) => {                  // a pop's overshoot (asides only, R138: the house pop peaks near 1.1)
  const c1 = 1.9, c3 = c1 + 1;
  return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
};
const clipFrame = (t: number, t0: number, n: number) => Math.min(n, Math.max(1, Math.floor((t - t0) * FPS + 1e-6) + 1));

// the plug assembly's place and scale at t: popping in, then rising out of the way (contactT: the click; riseT: the rise)
const plugPose = (contactT: number, riseT: number, t: number) => {
  const p = A1.plug;
  const clipT0 = contactT - (p.contactFrame - 1) / FPS;
  const inP = clamp01((t - clipT0) / p.inS);
  const r = prog(t, riseT, p.riseS);
  const s = lerp(p.s0, p.s1, r) * lerp(0.82, 1, backOut(inP));
  return {clipT0, op: Math.min(1, inP * 2), cx: lerp(p.cx0, p.cx1, r), cy: lerp(p.cy0, p.cy1, r), s};
};
type Pose = ReturnType<typeof plugPose>;
const onScreen = (pose: Pose, [x, y]: [number, number]): [number, number] =>
  [pose.cx + (x - A1.plug.w / 2) * pose.s, pose.cy + (y - A1.plug.h / 2) * pose.s];

const Burst: React.FC<{d: number; at: [number, number]; k: number; id: string}> = ({d, at, k, id}) => {
  if (d < -0.001 || d > 0.42) return null;
  const [x, y] = at;
  const flash = Math.max(0, 1 - d / 0.16);
  const ray = clamp01(d / 0.07), rayOut = clamp01((d - 0.08) / 0.16);
  const rays = [...Array(11)].map((_, i) => {
    const ang = (-80 + i * 32 + (i % 3) * 7) * Math.PI / 180;
    const len = k * [34, 22, 40, 26, 30, 44, 24, 36, 20, 32, 28][i];
    return {ang, r0: 8 + len * 0.6 * rayOut, r1: 8 + len * ray};
  });
  const bits = [...Array(7)].map((_, i) => {
    const ang = (-150 + i * 47) * Math.PI / 180, v = k * (160 + (i % 3) * 60);
    return {x: x + Math.cos(ang) * v * d, y: y + Math.sin(ang) * v * d + 520 * d * d, o: clamp01(1 - d / 0.4)};
  });
  return (
    <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
      <defs>
        <radialGradient id={`tjFlash${id}`}>
          <stop offset="0%" stopColor="#ffffff" stopOpacity={1} />
          <stop offset="35%" stopColor="#fff2b8" stopOpacity={0.85} />
          <stop offset="100%" stopColor="#ffb13b" stopOpacity={0} />
        </radialGradient>
        <filter id={`tjSparkGlow${id}`} x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="3" result="b" />
          <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>
      <circle cx={x} cy={y} r={k * 46 * (0.6 + 0.4 * ray)} fill={`url(#tjFlash${id})`} opacity={flash} />
      <g filter={`url(#tjSparkGlow${id})`} opacity={1 - rayOut}>
        {rays.map((r, i) => (
          <line key={i} x1={x + Math.cos(r.ang) * r.r0} y1={y + Math.sin(r.ang) * r.r0} x2={x + Math.cos(r.ang) * r.r1}
            y2={y + Math.sin(r.ang) * r.r1} stroke={i % 2 ? '#fff6d0' : '#ffd36b'} strokeWidth={3} strokeLinecap="round" />
        ))}
      </g>
      <g filter={`url(#tjSparkGlow${id})`}>
        {bits.map((b, i) => <circle key={i} cx={b.x} cy={b.y} r={2.6} fill="#fff1b0" opacity={b.o} />)}
      </g>
    </svg>
  );
};

const bez = (p0: number[], p1: number[], p2: number[], p3: number[], u: number) => {
  const v = 1 - u;
  return [0, 1].map((i) => v * v * v * p0[i] + 3 * v * v * u * p1[i] + 3 * v * u * u * p2[i] + u * u * u * p3[i]);
};
// a source's line: drawn on from the socket down to it, then light flowing up it; a bright pulse runs up once
const SourceLine: React.FC<{from: [number, number]; to: [number, number]; t: number; t0: number; id: string}> = ({from, to, t, t0, id}) => {
  const draw = prog(t, t0 + 0.04, 0.3);
  if (draw <= 0) return null;
  const dy = to[1] - from[1];
  const c1 = [from[0], from[1] + dy * 0.55], c2 = [to[0], to[1] - dy * 0.5];
  const d = `M${from[0]} ${from[1]} C${c1[0]} ${c1[1]} ${c2[0]} ${c2[1]} ${to[0]} ${to[1]}`;
  const flow = clamp01((t - t0 - 0.34) / 0.2);
  const pu = (t - t0 - 0.34) / 0.38;
  const pulse = pu > 0 && pu < 1 ? bez([from[0], from[1]], c1, c2, [to[0], to[1]], 1 - pu) : null;
  return (
    <g>
      <path d={d} pathLength={1} fill="none" stroke={CYAN} strokeWidth={8} strokeLinecap="round" opacity={0.55}
        strokeDasharray="1 1" strokeDashoffset={1 - draw} filter={`url(#tjGlow${id})`} />
      <path d={d} pathLength={1} fill="none" stroke={CORE} strokeWidth={2.6} strokeLinecap="round"
        strokeDasharray="1 1" strokeDashoffset={1 - draw} />
      <path d={d} pathLength={1} fill="none" stroke="#ffffff" strokeWidth={3.4} strokeLinecap="round" opacity={0.85 * flow}
        strokeDasharray="0.035 0.11" strokeDashoffset={(t - t0) * 0.55} filter={`url(#tjGlow${id})`} />
      {pulse && <circle cx={pulse[0]} cy={pulse[1]} r={6} fill="#ffffff" filter={`url(#tjGlow${id})`} />}
      <defs>
        <filter id={`tjGlow${id}`} x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="4" result="b" />
          <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>
    </g>
  );
};

const ClipSource: React.FC<{t: number; t0: number; cx: number; cy: number; size: number; frames: number; dir: string;
  name: string; rise?: boolean}> = ({t, t0, cx, cy, size: S, frames, dir, name, rise}) => {
  if (t < t0) return null;
  const k = clipFrame(t, t0, frames);
  // the server rises from below its clip's bottom edge: that edge faded, so it comes up out of nothing
  const mask: React.CSSProperties = rise ? {WebkitMaskImage: 'linear-gradient(to bottom, black 84%, transparent 97%)'} : {};
  return (
    <div style={{position: 'absolute', left: cx - S / 2, top: cy - S / 2, width: S, height: S,
      opacity: clamp01((t - t0) / 0.07), filter: SHADOW, ...mask}}>
      <Img src={frame(dir, name, k)} style={{width: S, height: S}} />
    </div>
  );
};

// the database (PostgreSQL's glossy art, R362): drops in from above, lands with a squash and a small hop, its bands
// glow up and a glint crosses it
const DbDrop: React.FC<{a: OpeningArtAside; t: number; t0: number}> = ({a, t, t0}) => {
  if (t < t0) return null;
  const {cx, cy, h} = A1.db;
  const S = (h * 1024) / 815;                       // the can is 815 px tall in its 1024
  const FALL = 0.22;
  const u = clamp01((t - t0) / FALL);
  const d = t - t0 - FALL;
  let y = -170 * (1 - u * u);
  let sx = 1, sy = 1;
  if (d >= 0) {
    const q = Math.max(0, 1 - d / 0.11);
    sx = 1 + 0.07 * q * q;
    sy = 1 - 0.09 * q * q;
    y = -14 * Math.sin(Math.PI * clamp01((d - 0.06) / 0.22));
  }
  const glow = prog(t, t0 + FALL + 0.08, 0.45);
  const sw = prog(t, t0 + FALL + 0.35, 0.5);
  const pos = lerp(-30, 115, sw);
  const mask = {WebkitMaskImage: `url(${staticFile(a.files.db)})`, WebkitMaskSize: '100% 100%'} as React.CSSProperties;
  return (
    <div style={{position: 'absolute', left: cx - (512.5 * S) / 1024, top: cy - (531.5 * S) / 1024 + y, width: S,
      height: S, opacity: clamp01((t - t0) / 0.06), transform: `scale(${sx}, ${sy})`, transformOrigin: '50% 91%'}}>
      <Img src={staticFile(a.files.db)} style={{width: S, height: S, filter: SHADOW}} />
      <Img src={staticFile(a.files.bands)} style={{position: 'absolute', left: 0, top: 0, width: S, height: S,
        filter: 'blur(5px)', opacity: 0.25 + 0.75 * glow, mixBlendMode: 'screen'}} />
      <div style={{position: 'absolute', left: 0, top: 0, width: S, height: S, ...mask, mixBlendMode: 'screen',
        opacity: sw > 0 && sw < 1 ? 0.9 : 0,
        background: `linear-gradient(110deg, transparent ${pos - 10}%, rgba(255,255,255,0.85) ${pos}%, transparent ${pos + 10}%)`}} />
    </div>
  );
};

export const TjConnectSources: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const [click, rise, fileT, dbT, serverT] = [0, 1, 2, 3, 4].map((j) => beat(a, j));
  const p = A1.plug;
  const pose = plugPose(click, rise, t);
  const origin = onScreen(pose, p.plateBottom);
  const at = plugPose(click, rise, click);           // the spark bursts where the rim meets the socket, at the click
  const k = t >= pose.clipT0 ? clipFrame(t, pose.clipT0, p.frames) : 0;
  const lines: [[number, number], number][] = [[A1.sheet.lineTo, fileT], [A1.db.lineTo, dbT], [A1.server.lineTo, serverT]];
  return (
    <Placed a={a} cx0={A1.cx} cy0={A1.cy}>
      <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
        {lines.map(([to, t0], i) => (
          <SourceLine key={i} id={String(i)} from={[origin[0], origin[1] - 6]} to={to} t={t} t0={t0} />
        ))}
      </svg>
      <ClipSource t={t} t0={fileT} cx={A1.sheet.cx} cy={A1.sheet.cy} size={A1.sheet.size} frames={A1.sheet.frames}
        dir={a.files.sheet} name="sheet" />
      <DbDrop a={a} t={t} t0={dbT} />
      <ClipSource t={t} t0={serverT} cx={A1.server.cx} cy={A1.server.cy} size={A1.server.size}
        frames={A1.server.frames} dir={a.files.server} name="server" rise />
      {k > 0 ? (
        <div style={{position: 'absolute', left: 0, top: 0, width: p.w, height: p.h, opacity: pose.op,
          transformOrigin: '0 0', filter: SHADOW,
          transform: `translate(${pose.cx - p.w * pose.s / 2}px, ${pose.cy - p.h * pose.s / 2}px) scale(${pose.s})`}}>
          <Img src={frame(a.files.plug, 'plug', k)} style={{width: p.w, height: p.h}} />
        </div>
      ) : null}
      <Burst d={t - click} at={onScreen(at, [p.contact[0] - 6, p.contact[1] - 80])} k={1} id="a" />
      <Burst d={t - click - 0.03} at={onScreen(at, [p.contact[0] - 3, p.contact[1] + 78])} k={0.6} id="b" />
    </Placed>
  );
};

// ------------------------------------------------------------------------------------------------ B1: the pills
const B1 = {
  clip: {frames: 44, slideAt: 0.64, x: 76.5, y: 261.4, w: 602, h: 411},   // the board's clip; its bars slide out
  snapS: 0.2, h: 80, fontPx: 50,                                            // at frame 20, 0.64 s in
  pills: [
    {text: 'SUM(Flights)', color: '#009b7f', w: 347, inS: 0.42, from: [-420, 40, -24], float: [170, 106, -2], dock: [104, 100]},
    {text: 'Reporting Airline', color: '#4590b3', w: 438, inS: 0.42, from: [-520, 420, 20], float: [140, 206, 2],
      dock: [104, 182]},
  ],
  cx: 383, cy: 386,
};
const shade = (hex: string, k: number) => {        // k > 0 lighter, k < 0 darker
  const n = parseInt(hex.slice(1), 16);
  const c = [n >> 16, (n >> 8) & 255, n & 255].map((v) => Math.round(k > 0 ? v + (255 - v) * k : v * (1 + k)));
  return `rgb(${c.join(',')})`;
};

export const TjBarPills: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const ins = [0, beat(a, 0)], snapAt = beat(a, 1);
  const c = B1.clip;
  const clipT0 = snapAt - c.slideAt;                 // anchored on the snap: the bars slide out on "split"
  const n = Math.min(c.frames, Math.max(1, Math.floor((t - clipT0) * FPS + 1e-6) + 1));
  return (
    <Placed a={a} cx0={B1.cx} cy0={B1.cy}>
      {t >= clipT0 ? (
        <div style={{position: 'absolute', left: c.x, top: c.y, width: c.w, height: c.h,
          filter: 'drop-shadow(0 14px 18px rgba(0,0,0,0.38))'}}>
          <Img src={frame(a.files.bars, 'b1_slide', n)} style={{width: c.w, height: c.h}} />
        </div>
      ) : null}
      {B1.pills.map((p, i) => {
        const inAt = ins[i];
        if (t < inAt) return null;
        const k = prog(t, inAt, p.inS);
        const s = prog(t, snapAt, B1.snapS);
        const fx = lerp(p.from[0], p.float[0], k), fy = lerp(p.from[1], p.float[1], k) - 70 * Math.sin(Math.PI * k);
        const fr = lerp(p.from[2], p.float[2], k);
        const x = lerp(fx, p.dock[0], s), y = lerp(fy, p.dock[1], s), r = lerp(fr, 0, s);
        const flash = Math.max(0, 1 - Math.abs(t - (snapAt + B1.snapS)) / 0.16) * (t > snapAt ? 1 : 0);
        return (
          <div key={i} style={{position: 'absolute', left: x, top: y, width: p.w, height: B1.h, borderRadius: B1.h / 2,
            transform: `rotate(${r}deg)`, opacity: Math.min(1, k * 3),
            background: `linear-gradient(180deg, ${shade(p.color, 0.1)} 0%, ${p.color} 48%, ${shade(p.color, -0.06)} 100%)`,
            boxShadow: `0 8px 16px rgba(0,0,0,0.35), 0 0 0 ${4 * flash}px rgba(255,255,255,${0.85 * flash}),
              0 0 ${26 * flash}px rgba(255,240,200,${0.8 * flash})`,
            display: 'flex', alignItems: 'center', paddingLeft: 34, boxSizing: 'border-box',
            fontFamily: '"Segoe UI", sans-serif', fontWeight: 400, fontSize: B1.fontPx, color: '#ffffff',
            whiteSpace: 'nowrap', letterSpacing: 0.2}}>
            {p.text}
          </div>
        );
      })}
    </Placed>
  );
};

// ---------------------------------------------------------------------------------------------- C2: the chip
const C2 = {left: 120, top: 420, scale: 1.35, pinFrames: 24, pinFallS: 0.3, pinFrom: -116.5, cx: 385, cy: 361};

// Tableau's geographic-role globe: a filled blue disc with white meridians and parallels (its Data pane icon)
const Globe: React.FC<{size: number}> = ({size}) => (
  <svg width={size} height={size} viewBox="0 0 40 40">
    <circle cx={20} cy={20} r={18} fill="#4f86a1" />
    <g fill="none" stroke="#ffffff" strokeWidth={2.4}>
      <ellipse cx={20} cy={20} rx={8} ry={17} />
      <line x1={20} y1={3} x2={20} y2={37} />
      <line x1={3.5} y1={20} x2={36.5} y2={20} />
      <path d="M6.5 11.5 Q20 15 33.5 11.5" />
      <path d="M6.5 28.5 Q20 25 33.5 28.5" />
    </g>
  </svg>
);

export const TjMapChip: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const land = beat(a, 0);
  const pinAt = land - C2.pinFallS, globeAt = land + 0.08, tagAt = land + 0.33;
  const fin = prog(t, 0, CHIPS_IN_S);                // FieldChips' entrance: rise 20 px and fade in
  const slide = prog(t, 0, 0.25);                    // and its chip's 16 px slide from the left
  const ICON = 50;
  // the Abc folds away and the globe unfolds in its place (a flip on the vertical axis), with a small swell
  const flipA = clamp01((t - globeAt) / 0.14), flipB = clamp01((t - globeAt - 0.14) / 0.16);
  const swell = t > globeAt + 0.14 ? 1 + 0.18 * Math.sin(Math.PI * clamp01((t - globeAt - 0.14) / 0.36)) : 1;
  // the pin: Blender's spin frames over its fall (gravity's ease-in), then its settle frames
  const FALL = C2.pinFallS;
  const pk = clamp01((t - pinAt) / FALL);
  const pn = t < pinAt + FALL ? Math.max(1, Math.floor(pk * 11.999) + 1)
    : Math.min(C2.pinFrames, 12 + Math.floor((t - pinAt - FALL) * FPS) + 1);
  const PIN_W = 240, PIN_TIP_Y = 366 / 480 * PIN_W;  // the pin's tip at (240, 366) of its 480
  const pinX = 14 + ICON / 2;
  const pinY = lerp(C2.pinFrom, 0, pk * pk);
  const tagK = prog(t, tagAt, 0.35);
  return (
    <Placed a={a} cx0={C2.cx} cy0={C2.cy}>
      <div style={{position: 'absolute', left: C2.left, top: C2.top, transform: `translate(0px, ${lerp(20, 0, fin)}px)
        scale(${C2.scale})`, transformOrigin: '0 0', opacity: fin}}>
        <div style={{position: 'relative', display: 'flex', alignItems: 'center', gap: 14, padding: '10px 26px 10px 14px',
          height: 72, boxSizing: 'border-box', borderRadius: 10, background: '#eceef0', border: '2px solid #c4cacf',
          boxShadow: '0 10px 24px rgba(0,0,0,0.30)', transform: `translateX(${lerp(-16, 0, slide)}px)`}}>
          <div style={{position: 'relative', width: ICON, height: ICON, flex: 'none'}}>
            <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center',
              transform: `scaleX(${1 - flipA})`, opacity: flipA >= 1 ? 0 : 1}}>
              <span style={{...FONT.body, fontWeight: 700, fontSize: 25, color: '#4e7d91', letterSpacing: -0.5}}>Abc</span>
            </div>
            <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center',
              transform: `scaleX(${flipB}) scale(${swell})`, opacity: flipB > 0 ? 1 : 0}}>
              <Globe size={40} />
            </div>
          </div>
          <span style={{...FONT.body, fontWeight: 400, fontSize: 38, lineHeight: '46px', color: '#262626', whiteSpace: 'nowrap'}}>
            {a.name ?? 'Dest State Name'}</span>
          {t >= pinAt && (
            <>
              <div style={{position: 'absolute', left: pinX - 24 * lerp(0.3, 1, pk), top: -6, width: 48 * lerp(0.3, 1, pk),
                height: 12, borderRadius: '50%', background: 'rgba(40,20,10,0.35)', filter: 'blur(3px)', opacity: pk}} />
              <Img src={frame(a.files.pin, 'pin', pn)}
                style={{position: 'absolute', left: pinX - PIN_W / 2, top: 4 - PIN_TIP_Y + pinY, width: PIN_W, height: PIN_W,
                  opacity: clamp01((t - pinAt) / 0.1)}} />
            </>
          )}
        </div>
        <div style={{marginTop: 14, display: 'inline-block', opacity: tagK, transform: `translateY(${lerp(10, 0, tagK)}px)`,
          background: B.brown, border: `3px solid ${B.mutedGold}`, borderRadius: 12, padding: '6px 18px',
          boxShadow: '0 8px 20px rgba(0,0,0,0.30)'}}>
          <span style={{...FONT.heading, fontSize: 32, lineHeight: '40px', color: TOKENS.color.variant.dark.heading,
            whiteSpace: 'nowrap'}}>{a.tag ?? 'Geographic role'}</span>
        </div>
      </div>
    </Placed>
  );
};

// ------------------------------------------------------------------------------------------- D2D1: the dashboard
const D = {
  panel: {x: 116, y: 100, w: 566, pad: 14, gap: 10, mapH: 262, barsH: 296, h: 596},
  map: {s: 0.52, left: -13.6, top: -60.8, frames: 32, txFrames: 10},
  bars: {s: 0.56, left: -44.6, top: -17.8, frames: 62, resort: [18, 42], glow: [46, 62]},
  texasPt: [238.0, 152.4], barPt: [128.5, 41.0], texasTag: 'Texas', airTag: 'WN',
  flyS: 0.5, cx: 386, cy: 406,
};
// the panel's rest pose: tilted in depth, its left edge (by title-safe) nearest, its right edge (by David) away
const TILT = {ry: 12, rx: 4, rz: -2};
// a segment of Blender frames played from `at`, held on its last
const seg = (t: number, at: number, f0: number, f1: number) => Math.min(f1, f0 + Math.max(0, Math.floor((t - at) * FPS)));

const Pointer: React.FC<{x: number; y: number; press: number; o: number}> = ({x, y, press, o}) => (
  <svg width={60} height={70} viewBox="0 0 30 35" style={{position: 'absolute', left: x - 2, top: y - 2, opacity: o,
    transform: `scale(${1 - 0.14 * press})`, transformOrigin: '2px 2px', filter: 'drop-shadow(2px 4px 4px rgba(0,0,0,0.45))',
    overflow: 'visible'}}>
    <path d="M1 1 L1 26 L7 20.5 L11 30 L15.2 28.2 L11.2 19 L19 19 Z" fill="#ffffff" stroke="#1d1d1d" strokeWidth={1.6}
      strokeLinejoin="round" />
  </svg>
);

const Ring: React.FC<{x: number; y: number; t: number; at: number}> = ({x, y, t, at}) => {
  if (t < at || t > at + 0.55) return null;
  const k = clamp01((t - at) / 0.55);
  const r = lerp(8, 50, 1 - (1 - k) * (1 - k));
  return (
    <svg width={140} height={140} style={{position: 'absolute', left: x - 70, top: y - 70, overflow: 'visible'}}>
      <circle cx={70} cy={70} r={r} fill="none" stroke={ACC} strokeWidth={lerp(7, 1.5, k)} opacity={1 - k} />
      <circle cx={70} cy={70} r={r * 0.55} fill={ACC} opacity={0.22 * (1 - k)} />
    </svg>
  );
};

// a filter tag: a funnel and a word; gold with brown text on the bars' well, brown with cream text on the map's sheet
const Tag: React.FC<{text: string; x: number; y: number; k: number; dark: boolean}> = ({text, x, y, k, dark}) => {
  if (k <= 0) return null;
  const bg = dark ? B.brown : B.gold, fg = dark ? B.cream : B.brown;
  return (
    <div style={{position: 'absolute', left: x, top: y, opacity: k, transform: `translateY(${lerp(12, 0, k)}px)`,
      display: 'flex', alignItems: 'center', gap: 10, background: bg, borderRadius: 26, padding: '4px 20px 4px 14px',
      boxShadow: '0 6px 14px rgba(0,0,0,0.35)', border: `2px solid ${B.mutedGold}`}}>
      <svg width={30} height={30} viewBox="0 0 24 24"><path d="M3 4 H21 L14 12.5 V19 L10 21 V12.5 Z" fill={fg} /></svg>
      <span style={{...FONT.heading, fontSize: 40, lineHeight: '48px', color: fg, whiteSpace: 'nowrap'}}>{text}</span>
    </div>
  );
};

export const TjDashSnap: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const [lockAt, clickAt, filterAt, exploreAt] = [0, 1, 2, 3].map((j) => beat(a, j));
  const P = D.panel;
  const TW = P.w - 2 * P.pad;
  // D2's entrance: the two sheets fly in (0.5 s from t0) and the frame snaps on round them at the lock
  const frameO = prog(t, lockAt - 0.05, 0.12);
  const frameS = lerp(1.035, 1, prog(t, lockAt - 0.05, 0.2));
  const flash = t >= lockAt - 0.03 ? Math.sin(Math.PI * clamp01((t - lockAt + 0.03) / 0.42)) : 0;
  const fly = (delay: number, dx: number, dy: number, rot: number) => {
    const k = prog(t, delay, D.flyS);
    const settle = t >= lockAt ? lerp(1.025, 1, prog(t, lockAt, 0.14)) : 1;
    return {transform: `translate(${lerp(dx, 0, k)}px, ${lerp(dy, 0, k)}px) rotate(${lerp(rot, 0, k)}deg)
      scale(${lerp(0.82, 1, k) * settle})`, opacity: clamp01(k * 3)};
  };
  // D1 from "click": its moments from the beats, as the preview's
  const pointerInAt = clickAt - 0.55, mapTxAt = clickAt + 0.03, shrinkAt = filterAt, texasTagAt = filterAt + 0.25;
  const resortAt = filterAt + 0.47, pointerToBarAt = exploreAt - 0.75, barClickAt = exploreAt;
  const glowAt = exploreAt + 0.02, mapAirAt = exploreAt + 0.1, airTagAt = exploreAt + 0.55;
  const mapN = t < mapAirAt ? (t < mapTxAt ? 1 : seg(t, mapTxAt, 1, D.map.txFrames))
    : seg(t, mapAirAt, D.map.txFrames + 1, D.map.frames);
  let barsN = 1;
  if (t >= glowAt) barsN = seg(t, glowAt, D.bars.glow[0], D.bars.frames);
  else if (t >= resortAt) barsN = seg(t, resortAt, D.bars.resort[0], D.bars.glow[0] - 1);
  else if (t >= shrinkAt) barsN = seg(t, shrinkAt, 1, D.bars.resort[0] - 1);
  const mapTop = P.pad, barsTop = P.pad + P.mapH + P.gap;
  // the pointer: in from below right of Texas, the click, a step aside, then to the bar
  let ptr: {x: number; y: number; press: number; o: number} | null = null;
  if (t >= pointerInAt) {
    const tx = [P.pad + D.texasPt[0], mapTop + D.texasPt[1]];
    const bar = [P.pad + D.barPt[0], barsTop + D.barPt[1]];
    const start = [tx[0] + 170, tx[1] + 150];
    const aside = [tx[0] + 46, tx[1] + 58];
    const k1 = prog(t, pointerInAt, clickAt - 0.06 - pointerInAt);
    let x = lerp(start[0], tx[0], k1), y = lerp(start[1], tx[1], k1);
    const k2 = prog(t, clickAt + 0.25, 0.4);
    x = lerp(x, aside[0], k2);
    y = lerp(y, aside[1], k2);
    const k3 = prog(t, pointerToBarAt, barClickAt - 0.06 - pointerToBarAt);
    x = lerp(x, bar[0], k3);
    y = lerp(y, bar[1], k3);
    const press = Math.max(clamp01(1 - Math.abs(t - clickAt - 0.03) / 0.08), clamp01(1 - Math.abs(t - barClickAt - 0.03) / 0.08));
    ptr = {x, y, press, o: clamp01((t - pointerInAt) / 0.15) * (1 - prog(t, barClickAt + 0.5, 0.3))};
  }
  const tagTx = prog(t, texasTagAt, 0.3), tagAir = prog(t, airTagAt, 0.3);
  return (
    <Placed a={a} cx0={D.cx} cy0={D.cy}>
      <div style={{position: 'absolute', left: P.x, top: P.y, width: P.w, height: P.h,
        transform: `perspective(1800px) rotateY(${TILT.ry}deg) rotateX(${TILT.rx}deg) rotateZ(${TILT.rz}deg)
          scale(${frameS})`, transformOrigin: '0% 50%'}}>
        <div style={{position: 'absolute', inset: 0, borderRadius: 16, background: B.brown, opacity: frameO,
          border: `3px solid ${B.mutedGold}`, boxSizing: 'border-box', borderColor: flash > 0.05 ? B.gold : B.mutedGold,
          boxShadow: `8px 14px 18px rgba(0,0,0,0.42), 0 0 ${Math.round(34 * flash)}px ${Math.round(7 * flash)}px rgba(248,226,180,${0.95 * flash})`}} />
        <div style={{position: 'absolute', left: P.pad, top: mapTop, width: TW, height: P.mapH, borderRadius: 10,
          overflow: 'hidden', background: B.cream, boxShadow: 'inset 0 2px 6px rgba(0,0,0,0.18)', ...fly(0, -460, -170, -14)}}>
          <Img src={frame(a.files.map, 'dmap', mapN)} style={{position: 'absolute', left: D.map.left, top: D.map.top,
            width: 1080 * D.map.s, height: 720 * D.map.s}} />
          <Tag text={D.airTag} x={TW - 142} y={P.mapH - 64} k={tagAir} dark />
        </div>
        <div style={{position: 'absolute', left: P.pad, top: barsTop, width: TW, height: P.barsH, borderRadius: 10,
          overflow: 'hidden', background: WELL, boxShadow: 'inset 0 2px 6px rgba(0,0,0,0.3)', ...fly(0.08, -460, 300, 10)}}>
          <Img src={frame(a.files.bars, 'dbars', barsN)} style={{position: 'absolute', left: D.bars.left, top: D.bars.top,
            width: 1136 * D.bars.s, height: 588 * D.bars.s}} />
          <Tag text={D.texasTag} x={TW - 200} y={16} k={tagTx} dark={false} />
        </div>
        <Ring x={P.pad + D.texasPt[0]} y={mapTop + D.texasPt[1]} t={t} at={clickAt} />
        <Ring x={P.pad + D.barPt[0]} y={barsTop + D.barPt[1]} t={t} at={barClickAt} />
        {ptr ? <Pointer {...ptr} /> : null}
      </div>
    </Placed>
  );
};
