import React from 'react';
import {KineticType} from './KineticType.jsx';
import {MotionGraphics} from './MotionGraphics.jsx';
import {SceneArt, sceneAction} from './SceneArt.jsx';
import {StoryAnimation} from './StoryAnimation.jsx';
import {TreeAnimation} from './TreeAnimation.jsx';
import {Captions} from './Captions.jsx';

const templateNames = {
  question_hook: 'Question', character_problem: 'Character', concept_diagram: 'Concept',
  cause_effect: 'Cause and effect', steps: 'Steps', comparison: 'Comparison',
};

const actionNames = {
  scroll: 'Scrolling', climb: 'Climb', connect: 'Diagram', compare: 'Comparison',
  organize: 'Checklist', countdown: 'Timer', narration: 'Narration',
};

export function sceneLabel(scene, style) {
  if (style === 'kinetic_typography') return scene.narration.split(/\s+/).slice(0, 3).join(' ');
  if (scene.action === 'story' && scene.beat) return {
    payday: 'Payday', empty_wallet: 'Empty wallet', introduce: 'Character', bills: 'Bills',
    spending: 'Purchases', save_first: 'Save first', budget_split: 'Budget', savings_growth: 'Savings',
    train: 'Train', station: 'Station', crossing: 'Crossing',
    tree_forest: 'Little tree', tree_stretch: 'Reaching up', tree_roots: 'The roots', tree_mentor: 'Old tree',
    tree_rest: 'Rain and sun', tree_growth: 'New growth', tree_reflection: 'At your own pace',
  }[scene.beat.kind];
  if (scene.metric) return 'Data comparison';
  return actionNames[sceneAction(scene)] ?? templateNames[scene.template];
}

const formats = {
  stickman: ['#152321', 'radial-gradient(ellipse at 45% 40%, #253b34 0%, #152321 73%)', '#0a1715'],
  whiteboard: ['#f8f2e5', 'radial-gradient(ellipse, #fff9eb 18%, #eee5d1)', '#263940'],
  motion_graphics: ['#18223c', 'radial-gradient(ellipse at 40% 35%, #233763, #151f36 75%)', '#111a30'],
  kinetic_typography: ['#281d34', 'radial-gradient(ellipse at 40% 40%, #3b2549, #231b31 73%)', '#231b31'],
  cinematic: ['#10131b', 'radial-gradient(ellipse at 35% 20%, #2c3a51, #10131b 75%)', '#10131b'],
};

function staging(motion, progress) {
  if (motion === 'enter') return {transform: `translateX(${-2 * (1 - progress) ** 4}%)`};
  if (motion === 'think') return {transform: `rotate(${1.5 * Math.sin(Math.PI * 2 * progress)}deg)`};
  if (motion === 'point') return {transform: `translateY(${3 * (1 - progress) ** 3}%)`};
  if (motion === 'pulse') return {transform: `scale(${1 + .04 * Math.sin(Math.PI * 2 * progress) ** 2})`};
  if (motion === 'reveal') return {opacity: .68 + .32 * (1 - (1 - progress) ** 5)};
  return {transform: `scale(${1 + .035 * progress})`};
}

const smooth = (value) => {
  const t = Math.min(1, Math.max(0, value));
  return t < .5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2;
};

export function cameraTransform(camera, progress) {
  const p = smooth(progress);
  if (camera === 'pull_out') return `scale(${1.14 - .1 * p})`;
  if (camera === 'pan_left') return `scale(1.12) translateX(${3.5 - 7 * p}%)`;
  if (camera === 'pan_right') return `scale(1.12) translateX(${-3.5 + 7 * p}%)`;
  if (camera === 'static') return 'scale(1.02)';
  return `scale(${1.03 + .1 * p})`;
}

export function transitionIn(transition, localFrame) {
  const kind = transition ?? 'slide';
  if (kind === 'fade') return {veil: '#000', veilOpacity: Math.max(0, 1 - localFrame / 10)};
  if (kind === 'flash') return {veil: '#fff', veilOpacity: Math.max(0, .9 - localFrame / 7)};
  if (kind === 'zoom') {
    const t = smooth(localFrame / 10);
    return {veil: '#000', veilOpacity: .55 * (1 - t), content: {transform: `scale(${1.16 - .16 * t})`, opacity: .4 + .6 * t}};
  }
  if (kind === 'slide') return {sweep: Math.max(0, 1 - localFrame / 6)};
  return {};
}

function Headline({text, localFrame, length, unit, vertical}) {
  const fadeIn = Math.min(1, Math.max(0, (localFrame - 4) / 10));
  const fadeOut = Math.min(1, Math.max(0, (length - localFrame) / 10));
  const shown = Math.min(fadeIn, fadeOut);
  if (!text || shown <= 0) return null;
  return <div data-headline style={{
    position: 'absolute', left: '7%', right: '7%', top: vertical ? '9%' : '8%', textAlign: 'center', color: '#fff',
    fontWeight: 800, fontSize: unit(vertical ? 7.2 : 4.6), lineHeight: 1.12, letterSpacing: '.02em', textTransform: 'uppercase',
    textShadow: '0 .08em .4em #000c, 0 0 .1em #000', opacity: shown, transform: `translateY(${(1 - fadeIn) * 12}%)`,
  }}>{text}</div>;
}

export function Video({plan, frame, imageUrl = (id) => `/stills/${id}`}) {
  const scene = plan.scenes.find(({end}) => frame < end) ?? plan.scenes.at(-1);
  const caption = scene.captions.find(({end}) => frame < end) ?? scene.captions.at(-1);
  const vertical = plan.height > plan.width;
  const scale = Math.min(plan.width, plan.height) / plan.width;
  const unit = (percent) => `${percent * scale}cqw`;
  const localFrame = frame - scene.start;
  const progress = localFrame / Math.max(1, scene.end - scene.start - 1);
  const style = plan.style ?? 'stickman';
  const kinetic = style === 'kinetic_typography';
  const motionGraphics = style === 'motion_graphics' || style === 'cinematic';
  const photo = Boolean(scene.image_id);
  const action = sceneAction(scene);
  const story = !kinetic && !photo && action === 'story' && scene.beat;
  const tree = story && scene.beat.kind.startsWith('tree_');
  const animatedText = kinetic || (!photo && action === 'narration' && !scene.metric);
  const blueMarble = scene.image_id === 'blue-marble';
  const [background, gradient] = formats[style];
  const entry = transitionIn(scene.transition, localFrame);
  const incoming = entry.sweep ?? 0;

  return <div data-style={style} style={{
    position: 'relative', width: '100%', aspectRatio: plan.width / plan.height, containerType: 'inline-size',
    overflow: 'hidden', background: tree && style === 'whiteboard' ? '#fffefa' : gradient,
    fontFamily: '"Segoe UI", Arial, sans-serif',
  }}>
    <div style={{position: 'absolute', inset: 0, ...entry.content}}>
    {photo && <>
      <img key={scene.image_id} data-scene-image src={imageUrl(scene.image_id)} alt="" style={{position: 'absolute', inset: 0,
        width: '100%', height: '100%', objectFit: blueMarble ? 'contain' : 'cover',
        transform: blueMarble ? `scale(${1.015 + .075 * progress})` : cameraTransform(scene.camera, progress),
        filter: 'saturate(.92) contrast(1.06)', background: blueMarble ? '#000' : undefined}} />
      <div style={{position: 'absolute', inset: 0, background: 'linear-gradient(180deg,#06091210 42%,#0609127c 77%,#060912eb)'}} />
    </>}
    {(!photo || kinetic) && <div data-visual={animatedText ? 'typography' : scene.metric ? 'data' : action}
      style={{position: 'absolute', inset: animatedText ? '12% 8% 20%' : story
        ? (vertical ? '10% 2% 24%' : '2% 4% 23%') : vertical ? '9% 2% 31%' : '1% 5% 25%'}}>
      <div style={{position: 'absolute', inset: 0, ...staging(scene.motion, progress)}}>
        {animatedText
          ? <KineticType caption={caption} scene={scene} frame={frame} vertical={vertical} style={style} />
          : tree ? <TreeAnimation beat={scene.beat} style={style} progress={progress} frame={localFrame} headline={scene.headline} />
          : story ? <StoryAnimation beat={scene.beat} style={style} progress={progress} frame={localFrame} />
          : motionGraphics
            ? <MotionGraphics scene={scene} progress={progress} vertical={vertical} />
            : <SceneArt scene={scene} frame={localFrame} progress={progress} style={style} vertical={vertical} />}
      </div>
    </div>}
    </div>
    {!kinetic && !tree && <Headline text={scene.headline} localFrame={localFrame} length={scene.end - scene.start} unit={unit} vertical={vertical} />}
    {entry.veilOpacity > 0 && <div style={{position: 'absolute', inset: 0, pointerEvents: 'none', background: entry.veil,
      opacity: entry.veilOpacity}} />}
    {incoming > 0 && <div style={{
      position: 'absolute', inset: 0, pointerEvents: 'none', background, opacity: incoming * .25,
      transform: `translateX(${100 * (1 - incoming)}%)`,
    }} />}
    {!animatedText && <Captions caption={caption} frame={frame} look={plan.caption_look ?? 'clean'} vertical={vertical} unit={unit} />}
  </div>;
}
