import React from 'react';
import {AbsoluteFill, Img, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {EditPass} from './EditPass';
import {EditPlan} from './plan';

// The Remotion-only final (R277; pipeline/edit/final_remotion.py): the layers pipeline.edit.ppro.final_quick puts in
// Premiere, drawn here in one render. The main body is the EditPass of the approved round's plan (the recording, the
// camera, the cursor, marks, corrections and blurs); every other layer is a clip of Premiere's own XML (the final's
// and the approved sequence's), placed as Premiere places it: its frames from `from` for `dur`, its media from frame
// `trim`, Scale (% of the media's size) and Center ((where its centre lands - frame / 2) / media size) as linear keys
// in the clip's own frames, or a Motion Position (fractions of the frame) set after the import; Opacity keys 0..100.
// Layers draw in order, bottom to top, over the body. The sound is mixed apart, by ffmpeg.
// A clip with alpha comes as its frames ("frames": PNGs ffmpeg decoded, src/<media frame, 5 digits>.png): Remotion's
// transparent OffthreadVideo shifts the colours of its own untagged ProRes renders (the recap card's brown #432613
// drew as (68, 34, 8); GOTCHAS), its opaque path and pictures don't.

export type Key = [number, number];
export type PointKey = [number, number, number];
export type FinalLayer = {
  name: string; kind: 'video' | 'image' | 'frames'; src: string; from: number; dur: number; trim?: number;
  ratio?: number;                 // frames: the media's frame rate over the composition's
  w: number; h: number; transparent?: boolean;
  at?: [number, number];          // drawn at its own size with its top left here (a caption title's box)
  position?: [number, number];    // Premiere's Motion Position, fractions of the frame (url.mov: aidvClipMotion)
  scale?: Key[]; center?: PointKey[]; opacity?: Key[];
};
export type FinalProps = {durationInFrames: number; fps: number; width: number; height: number;
  body: {at: number; dur: number; plan: EditPlan} | null; layers: FinalLayer[];
  noOverlayFonts?: boolean};      // overlays/fonts.ts: no page loads them (nothing here draws text with them)

// A key list's value at clip frame k: linear between keys, held before the first and after the last (Premiere's).
export const keyed = (keys: number[][] | undefined, k: number): number[] | undefined => {
  if (!keys || keys.length === 0) return undefined;
  if (k <= keys[0][0]) return keys[0].slice(1);
  for (let i = 0; i + 1 < keys.length; i++) {
    const a = keys[i], b = keys[i + 1];
    if (k <= b[0]) {
      const u = b[0] > a[0] ? (k - a[0]) / (b[0] - a[0]) : 1;
      return a.slice(1).map((v, j) => v + (b[j + 1] - v) * u);
    }
  }
  return keys[keys.length - 1].slice(1);
};

// The media frame a frames layer shows at its clip frame k, as Premiere picks it at another rate: the one under the
// time (trim + k) / fps.
export const frameFile = (l: FinalLayer, k: number) =>
  `${l.src}${String(Math.floor((((l.trim ?? 0) + k) * (l.ratio ?? 1)) + 1e-6)).padStart(5, '0')}.png`;

const LayerView: React.FC<{l: FinalLayer}> = ({l}) => {
  const k = useCurrentFrame();                         // the clip's own frame
  const {width: W, height: H} = useVideoConfig();
  const s = (keyed(l.scale, k)?.[0] ?? 100) / 100;
  const op = (keyed(l.opacity, k)?.[0] ?? 100) / 100;
  let x: number, y: number;
  if (l.at) {
    [x, y] = l.at;
  } else {
    const [cx, cy] = l.position ? [l.position[0] * W, l.position[1] * H]
      : (([u, v]) => [W / 2 + u * l.w, H / 2 + v * l.h])(keyed(l.center, k) ?? [0, 0]);
    x = cx - l.w * s / 2;
    y = cy - l.h * s / 2;
  }
  // a transform, not left/top, so a moving picture lands on fractions of a pixel as Premiere's does
  const style: React.CSSProperties = {position: 'absolute', left: 0, top: 0, width: l.w, height: l.h,
    transformOrigin: '0 0', transform: `translate(${x}px, ${y}px) scale(${l.at ? 1 : s})`};
  if (op <= 0) return null;
  return (
    <AbsoluteFill style={{opacity: op}}>
      {l.kind === 'image' ? <Img src={staticFile(l.src)} style={style} />
        : l.kind === 'frames' ? <Img src={staticFile(frameFile(l, k))} style={style} />
        : <OffthreadVideo src={staticFile(l.src)} trimBefore={l.trim ?? 0} transparent={!!l.transparent} muted
          style={style} />}
    </AbsoluteFill>
  );
};

export const Final: React.FC<FinalProps> = ({body, layers}) => (
  <AbsoluteFill style={{backgroundColor: 'black'}}>
    {body && (
      <Sequence from={body.at} durationInFrames={body.dur}>
        <EditPass {...body.plan} />
      </Sequence>
    )}
    {layers.map((l, i) => (
      <Sequence key={i} from={l.from} durationInFrames={Math.max(1, l.dur)} name={l.name}>
        <LayerView l={l} />
      </Sequence>
    ))}
  </AbsoluteFill>
);

export const EMPTY_FINAL: FinalProps = {durationInFrames: 30, fps: 30, width: 1920, height: 1080, body: null,
  layers: []};
