import React from 'react';
import {Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {RING_COLOR, RING_DOUBLE_GAP_S, RING_FADE_S, RING_GROW_S, RING_MAX_DIAMETER_PX, RING_STROKE_PX} from './constants';
import {Click, Pt} from './track';

// One ring grows from the click point and fades. R548: a double-click (click.n 2) is drawn as two quick rings, the
// second RING_DOUBLE_GAP_S after the first, so the picture alone reads as a double-click.
const Ring: React.FC<{t: number; until?: number; at: Pt; diameter: number; stroke: number}> = (
  {t, until, at, diameter, stroke}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const dt = frame / fps - t;
  if (dt < 0 || dt > RING_GROW_S + RING_FADE_S || (until !== undefined && frame / fps >= until)) return null;
  const d = interpolate(dt, [0, RING_GROW_S], [0, diameter],
    {extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic)});
  const opacity = interpolate(dt, [RING_GROW_S, RING_GROW_S + RING_FADE_S], [1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <div
      style={{
        position: 'absolute', left: at.x - d / 2, top: at.y - d / 2, width: d, height: d,
        borderRadius: '50%', border: `${stroke}px solid ${RING_COLOR}`, boxSizing: 'border-box', opacity,
      }}
    />
  );
};

export const ClickRing: React.FC<{click: Click; diameter?: number; stroke?: number; map?: (p: Pt) => Pt}> = (
  {click, diameter = RING_MAX_DIAMETER_PX, stroke = RING_STROKE_PX, map = (p) => p}) => {
  const at = map(click.at);
  const n = click.n === 2 ? 2 : 1;
  return (
    <>
      {Array.from({length: n}, (_, i) => (
        <Ring key={i} t={click.t + i * RING_DOUBLE_GAP_S} until={click.until} at={at} diameter={diameter}
          stroke={stroke} />
      ))}
    </>
  );
};
