import React, {useId} from 'react';
import {Character, PropArt, clamp, propNames, ramp} from './Artwork.jsx';

const themes = {
  stickman: {paper: '#152321', grid: '#6b978d', ink: '#f7eedc', accent: '#82e1ba', warm: '#ffc98a', fill: '#253e36', edge: '#55756a'},
  whiteboard: {paper: '#f8f2e5', grid: '#ad9f83', ink: '#1c303a', accent: '#176e69', warm: '#a84833', fill: '#e4eee1', edge: '#c3b798'},
};

export function sceneAction(scene) {
  if (scene.action && scene.action !== 'auto') return scene.action;
  if (scene.template === 'comparison') return 'compare';
  if (scene.template === 'cause_effect' || scene.secondary && scene.secondary !== 'default') return 'connect';
  if (scene.template === 'steps') return 'climb';
  return 'spotlight';
}

function Arrow({from, to, frame, color, bend = 0}) {
  const progress = ramp(frame, 9, 32);
  const [x, y] = from;
  const [endX, endY] = to;
  const angle = Math.atan2(endY - y - bend * 2, endX - x) * 180 / Math.PI;
  return <g fill="none" stroke={color} strokeWidth="4.5" strokeLinecap="round" strokeLinejoin="round">
    <path d={`M${x} ${y} Q${(x + endX) / 2} ${(y + endY) / 2 + bend} ${endX} ${endY}`}
      pathLength="100" strokeDasharray="100" strokeDashoffset={100 * (1 - progress)} />
    <path d="m-13-10 13 10-13 10" transform={`translate(${endX} ${endY}) rotate(${angle})`} opacity={ramp(progress, .84, 1)} />
  </g>;
}

function Node({name, x, y, frame, theme, whiteboard, scale = 1, caption = propNames[name], warm = false}) {
  const id = useId();
  const show = ramp(frame, 0, 16);
  const color = warm ? theme.warm : theme.accent;
  return <g transform={`translate(${x} ${y + (1 - show) * (whiteboard ? 0 : 12)}) scale(${scale})`} opacity={Math.min(1, .22 + show)}>
    <rect x="-76" y="-74" width="152" height="148" rx={whiteboard ? 12 : 25} fill={theme.paper} stroke={theme.edge}
      strokeWidth="2.4" strokeDasharray={whiteboard ? '5 5' : undefined} />
    <defs><clipPath id={id}><rect x="-66" y="-65" width={whiteboard ? 132 * show : 132} height="130" /></clipPath></defs>
    <g clipPath={`url(#${id})`} stroke={color} fill="none" strokeWidth="4.4" strokeLinecap="round" strokeLinejoin="round">
      <PropArt name={name} frame={Math.max(0, frame)} color={color} fill={theme.fill} />
    </g>
    {whiteboard && show > 0 && frame < 15 && <path d="m0 0 9-16-4 18z" fill={theme.warm}
      transform={`translate(${-45 + show * 91} ${Math.sin(show * Math.PI * 3) * 25})`} />}
    {caption && <text x="0" y="105" textAnchor="middle" fontSize="22" fontWeight="700" fill={theme.ink} opacity={ramp(frame, 5, 20)}>{caption}</text>}
  </g>;
}

function Stars({x, y, color, frame}) {
  return <g fill="none" stroke={color} strokeWidth="3" strokeLinecap="round">
    {[[0, 0], [24, -21], [40, 12]].map(([dx, dy], index) =>
      <path key={dx} d="M-8 0H8M0-8V8" transform={`translate(${x + dx} ${y + dy}) scale(${.6 + .25 * Math.sin(frame / 8 + index)})`} />)}
  </g>;
}

export function SceneArt({scene, frame, progress, style, vertical}) {
  const id = useId();
  const theme = themes[style] ?? themes.stickman;
  const whiteboard = style === 'whiteboard';
  const x = vertical ? 300 : 400;
  const y = vertical ? 300 : 210;
  const span = vertical ? 130 : 192;
  const stage = progress * 70;
  const action = sceneAction(scene);
  const prop = scene.prop ?? 'default';
  const second = scene.secondary === 'default' || !scene.secondary ? null : scene.secondary;
  const character = {ink: theme.ink, accent: theme.accent, fill: theme.paper};
  const node = {theme, whiteboard};
  let artwork;

  if (action === 'climb') {
    const levels = [[-172, 126], [-57, 74], [57, 22]];
    const step = clamp(progress / .72) * 2;
    const from = Math.min(1, Math.floor(step));
    const blend = step - from;
    const walkX = x + levels[from][0] + 42 + 114 * blend;
    const walkY = y + levels[from][1] - 52 * blend - 22 * Math.sin(blend * Math.PI);
    artwork = <>
      {levels.map(([dx, dy], index) => <g key={dx} transform={`translate(${x + dx} ${y + dy})`}>
        <rect width="108" height={146 - dy} rx="7" fill={theme.fill} stroke={theme.edge} strokeWidth="2.5" />
        <path d="M3 0h102" stroke={theme.accent} strokeWidth="5" opacity={.35 + .65 * ramp(stage, index * 7, index * 7 + 8)} />
      </g>)}
      <Character x={walkX} y={walkY} frame={frame} pose={progress < .72 ? 'walk' : 'point'} scale={1.13} {...character} />
      <Stars x={x + 117} y={y - 161} frame={frame} color={theme.warm} />
    </>;
  } else if (action === 'scroll') {
    artwork = <>
      <path d={`M${x - 226} ${y + 108}H${x + 222}`} stroke={theme.edge} strokeWidth="2" />
      <Character x={x - 113} y={y + 105} frame={frame} pose="scroll" scale={1.63} {...character} />
      <g transform={`translate(${x - 38} ${y - 24}) rotate(${-13 + 5 * Math.sin(frame / 9)}) scale(.78)`}
        fill="none" stroke={theme.accent} strokeWidth="5" strokeLinecap="round">
        <PropArt name="phone" frame={frame} color={theme.accent} fill={theme.fill} />
      </g>
      {[0, 1, 2].map((i) => <g key={i} transform={`translate(${x + 28 + i * 20} ${y - 100 + i * 62})`} opacity={ramp(stage, 4 + i * 10, 16 + i * 10)}>
        <rect width="118" height="43" rx="12" fill={theme.fill} stroke={theme.edge} strokeWidth="2" />
        <circle cx="20" cy="21" r="5" fill={i === 0 ? theme.warm : theme.accent} />
        <path d="M38 16h59m-59 11h42" fill="none" stroke={theme.accent} opacity=".65" strokeWidth="3" strokeLinecap="round" />
      </g>)}
    </>;
  } else if (action === 'connect' || action === 'compare') {
    const left = prop === 'default' ? (action === 'compare' ? 'cloud' : 'brain') : prop;
    const right = second ?? (action === 'compare' ? 'target' : 'reward');
    const compare = action === 'compare';
    artwork = <>
      {compare ? <g stroke={theme.edge} strokeWidth="2.5" strokeDasharray="6 7"><path d={`M${x} ${y - 105}v210`} /></g>
        : <Arrow from={[x - span + 82, y]} to={[x + span - 82, y]} frame={stage} color={theme.warm} bend={-28} />}
      <Node name={left} x={x - span} y={y} frame={stage} warm={compare} {...node} />
      <Node name={right} x={x + span} y={y} frame={stage - 15} {...node} />
    </>;
  } else if (action === 'organize' || action === 'countdown') {
    artwork = <>
      <Character x={x - 110} y={y + 98} frame={frame} scale={1.36} {...character} />
      {action === 'countdown' && <circle cx={x + 98} cy={y - 12} r="116" fill="none" stroke={theme.warm}
        strokeWidth="4.5" pathLength="100" strokeDasharray="100" strokeDashoffset={100 - 100 * progress}
        transform={`rotate(-90 ${x + 98} ${y - 12})`} />}
      <Node name={action === 'countdown' ? 'clock' : 'checklist'} x={x + 98} y={y - 12} frame={stage} scale={1.35} {...node} />
    </>;
  } else {
    const question = scene.template === 'question_hook' && prop === 'default';
    artwork = <>
      <circle cx={x} cy={y - 10} r="169" fill="none" stroke={theme.edge} strokeWidth="2.5" strokeDasharray="3 11" opacity=".65" />
      <Character x={x - 143} y={y + 105} frame={frame} pose={question || scene.motion === 'think' ? 'think' : 'point'} scale={1.25} {...character} />
      {question ? <text x={x + 22} y={y + 50} textAnchor="middle" fontSize={146 + 12 * ramp(stage, 0, 20)}
        fontWeight="800" fill={theme.warm}>?</text>
        : <Node name={prop} x={x + 40} y={y - 21} frame={stage} scale={1.38} {...node} />}
      <Stars x={x + 144} y={y - 112} frame={frame} color={theme.warm} />
    </>;
  }

  const width = x * 2;
  const height = vertical ? 640 : 428;
  const push = whiteboard ? 1 : 1 + .024 * progress;
  return <svg viewBox={`0 0 ${width} ${height}`} width="100%" height="100%" aria-hidden="true">
    <defs><pattern id={id} width="19" height="19" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill={theme.grid} /></pattern></defs>
    <rect x="7%" y="8%" width="86%" height="84%" rx="26" fill={`url(#${id})`} opacity={whiteboard ? '.42' : '.29'} />
    <path d={`M${x - 236} ${y + 152}h472`} stroke={theme.edge} strokeWidth="2" opacity=".42" />
    <g transform={`translate(${x} ${y}) scale(${push}) translate(${-x} ${-y})`}>{artwork}</g>
  </svg>;
}
