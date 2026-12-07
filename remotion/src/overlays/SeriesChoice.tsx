import React from 'react';
import {OpeningCard, OpeningCardLayer} from './OpeningCards';
import {SeriesCard, SeriesCardLayer} from './SeriesCard';

// The series card as the stage chose it (pipeline/edit/cta.py series_choice, series_layer): SeriesCard by default, or
// a layer naming another composition and its variant (Copper Tide: OpeningCard, copperTide). Whatever draws the
// stage's series layer (AvatarStage: the stage's stills and --flat; CtaPreview: tools/remotion_ctas.py's previews and
// checks) draws it through this, so they show the card the final's series layer renders. An unknown composition throws
// (the render fails loudly) rather than drawing another card.
export type SeriesLayer = (SeriesCardLayer & {composition?: 'SeriesCard'}) |
  (OpeningCardLayer & {composition: 'OpeningCard'});

export const SeriesChoice: React.FC<{o: SeriesLayer}> = ({o}) => {
  if (o.composition === 'OpeningCard') {
    return <OpeningCard o={o} />;
  }
  if (o.composition === undefined || o.composition === 'SeriesCard') {
    return <SeriesCard o={o} />;
  }
  throw new Error(`series card: no composition ${JSON.stringify((o as {composition?: unknown}).composition)}`);
};
