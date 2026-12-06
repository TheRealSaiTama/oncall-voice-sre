import React from "react";
import { Composition } from "remotion";
import { Demo, DEMO_FRAMES, FPS } from "./Demo";
import { Deck, SLIDES } from "./Deck";

export const Root: React.FC = () => (
  <>
    <Composition id="Demo" component={Demo} durationInFrames={DEMO_FRAMES} fps={FPS} width={1920} height={1080} />
    <Composition id="Deck" component={Deck} durationInFrames={SLIDES.length} fps={1} width={1920} height={1080} />
  </>
);
