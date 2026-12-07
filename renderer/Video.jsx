import React from 'react';
import {KineticType} from './KineticType.jsx';
import {MotionGraphics} from './MotionGraphics.jsx';
import {SceneArt, sceneAction} from './SceneArt.jsx';

const templateNames = {
  question_hook: 'Question', character_problem: 'Character', concept_diagram: 'Concept',
  cause_effect: 'Cause and effect', steps: 'Steps', comparison: 'Comparison',
};

const actionNames = {
  scroll: 'Scrolling', climb: 'Climb', connect: 'Diagram', compare: 'Comparison',
  organize: 'Checklist', countdown: 'Timer',
};

export function sceneLabel(scene, style) {
  if (style === 'kinetic_typography') return scene.narration.split(/\s+/).slice(0, 3).join(' ');
  if (scene.metric) return 'Data comparison';
  return actionNames[sceneAction(scene)] ?? templateNames[scene.template];
}

const formats = {
  stickman: ['#152321', 'radial-gradient(ellipse at 45% 40%, #253b34 0%, #152321 73%)', '#0a1715'],
  whiteboard: ['#f8f2e5', 'radial-gradient(ellipse, #fff9eb 18%, #eee5d1)', '#263940'],
  motion_graphics: ['#18223c', 'radial-gradient(ellipse at 40% 35%, #233763, #151f36 75%)', '#111a30'],
  kinetic_typography: ['#281d34', 'radial-gradient(ellipse at 40% 40%, #3b2549, #231b31 73%)', '#231b31'],
};

function staging(motion, progress) {
  if (motion === 'enter') return {transform: `translateX(${-2 * (1 - progress) ** 4}%)`};
  if (motion === 'think') return {transform: `rotate(${1.5 * Math.sin(Math.PI * 2 * progress)}deg)`};
  if (motion === 'point') return {transform: `translateY(${3 * (1 - progress) ** 3}%)`};
  if (motion === 'pulse') return {transform: `scale(${1 + .04 * Math.sin(Math.PI * 2 * progress) ** 2})`};
  if (motion === 'reveal') return {opacity: .68 + .32 * (1 - (1 - progress) ** 5)};
  return {transform: `scale(${1 + .035 * progress})`};
}

export function Video({plan, frame}) {
  const scene = plan.scenes.find(({end}) => frame < end) ?? plan.scenes.at(-1);
  const caption = scene.captions.find(({end}) => frame < end) ?? scene.captions.at(-1);
  const vertical = plan.height > plan.width;
  const scale = Math.min(plan.width, plan.height) / plan.width;
  const unit = (percent) => `${percent * scale}cqw`;
  const localFrame = frame - scene.start;
  const progress = localFrame / Math.max(1, scene.end - scene.start - 1);
  const style = plan.style ?? 'stickman';
  const kinetic = style === 'kinetic_typography';
  const motionGraphics = style === 'motion_graphics';
  const [background, gradient, captionColor] = formats[style];
  const incoming = Math.max(0, 1 - localFrame / 6);

  return <div data-style={style} style={{
    position: 'relative', width: '100%', aspectRatio: plan.width / plan.height, containerType: 'inline-size',
    overflow: 'hidden', background: gradient, fontFamily: '"Segoe UI", Arial, sans-serif',
  }}>
    <div data-visual={kinetic ? 'typography' : scene.metric ? 'data' : sceneAction(scene)}
      style={{position: 'absolute', inset: kinetic ? '12% 8% 20%' : vertical ? '9% 2% 31%' : '1% 5% 25%'}}>
      <div style={{position: 'absolute', inset: 0, ...staging(scene.motion, progress)}}>
        {kinetic
          ? <KineticType caption={caption} scene={scene} frame={frame} vertical={vertical} />
          : motionGraphics
            ? <MotionGraphics scene={scene} progress={progress} vertical={vertical} />
            : <SceneArt scene={scene} frame={localFrame} progress={progress} style={style} vertical={vertical} />}
      </div>
    </div>
    {incoming > 0 && <div style={{
      position: 'absolute', inset: 0, pointerEvents: 'none', background, opacity: incoming * .25,
      transform: `translateX(${100 * (1 - incoming)}%)`,
    }} />}
    {!kinetic && <div data-caption style={{position: 'absolute', left: '7%', right: '7%', bottom: vertical ? '13%' : '10%',
      display: 'flex', justifyContent: 'center', textAlign: 'center'}}>
      <span style={{
        background: captionColor, color: '#fffaf0',
        padding: `${unit(1.45)} ${unit(2.8)}`, borderRadius: unit(1.3),
        fontSize: unit(Math.min(4.7, Math.max(2.45, 265 / Math.max(1, caption.text.length)))),
        fontWeight: 700, lineHeight: 1.2, overflowWrap: 'anywhere', minWidth: 0,
      }}>{caption.text}</span>
    </div>}
  </div>;
}
