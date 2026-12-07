import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {Video} from './Video.jsx';

function Root() {
  return <Composition
    id="Stickman"
    component={Video}
    width={1280}
    height={720}
    fps={24}
    durationInFrames={1}
    calculateMetadata={({props: {plan}}) => ({
      width: plan.width,
      height: plan.height,
      fps: plan.fps,
      durationInFrames: plan.duration_in_frames,
    })}
  />;
}

registerRoot(Root);
