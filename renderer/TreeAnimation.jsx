import React from 'react';
import {clamp, ramp} from './Artwork.jsx';

const palette = {
  whiteboard: ['#fffefa', '#242723', '#7b9c6b', '#dce9d5', '#d39b26', '#84aeb5'],
  stickman: ['#f9f6ec', '#24322a', '#537e58', '#c7dfb9', '#d0971d', '#6c9eaa'],
  motion_graphics: ['#172c3d', '#f2f9e8', '#98d481', '#395d4e', '#f8cb70', '#7ed1e3'],
  cinematic: ['#17211b', '#f6f0dc', '#acc582', '#334838', '#f0bd68', '#81a9ab'],
};

const ground = 505;
const canopy = 'M-92-136Q-117-165-89-194Q-67-212-48-203Q-34-240 0-232Q34-242 53-204Q88-215 104-174Q115-147 93-133Q74-110 47-124Q18-102 0-123Q-21-105-48-124Q-78-108-92-136Z';
const branches = 'M-13 1Q-22-65-21-126L-60-167M13 1Q17-54 19-121L53-162';
const roots = [
  'M-12 3Q-28 31-78 58T-141 90M-80 59l-22-2M-113 78l-14 29',
  'M-3 2Q-3 54-28 77t-20 59M-20 67l-32 15',
  'M13 2Q36 34 74 46t57 57M63 45l26-9M113 73l17-2',
  'M7 4Q12 47 40 80t10 63M36 76l-6 32',
];

function Ink({path, visible = 1, color, width = 4, transform, fill = 'none'}) {
  return <path d={path} transform={transform} fill={fill} stroke={color} strokeWidth={width}
    strokeLinecap="round" strokeLinejoin="round" pathLength="1" strokeDasharray="1"
    strokeDashoffset={1 - clamp(visible)} />;
}

function Tree({x, size, height = 1, phase, draw = 1, expression, colors, quiet = false}) {
  const [, ink, leaf, wash] = colors;
  const sway = Math.sin(phase) * (quiet ? 1.4 : 4);
  return <g transform={'translate(' + x + ' ' + ground + ') scale(' + size + ') skewX(' + sway + ') scale(1 ' + height + ')'}>
    <path d={canopy} fill={wash} opacity={.86 * ramp(draw, .25, .87)} />
    <Ink path={canopy} visible={ramp(draw, .17, 1)} color={leaf} width={quiet ? 3 : 4.6} />
    <Ink path={branches} visible={draw} color={ink} width={quiet ? 3.4 : 5} />
    {!quiet && <g opacity={ramp(draw, .25, .61)} transform="translate(0 -164)">
      <path d="M-14-4h.3m27 0h.3" stroke={ink} strokeWidth="5.8" strokeLinecap="round" />
      <path d={expression === 'worried' ? 'M-10 12q10-10 20 0M-22-13l13-5m18 0 13 5'
        : expression === 'resting' ? 'M-23-4q8 8 16 0m14 0q8 8 16 0M-9 9q9 6 18 0' : 'M-10 7q10 14 20 0'}
        stroke={ink} strokeWidth="3.5" strokeLinecap="round" fill="none" />
    </g>}
  </g>;
}

function Roots({x, scale = 1, progress, color}) {
  return <g transform={'translate(' + x + ' ' + ground + ') scale(' + scale + ')'}>
    {roots.map((path, i) => <Ink key={path} path={path} color={color} width={3.8}
      visible={ramp(progress, .07 + i * .09, .63 + i * .08)} />)}
  </g>;
}

function Weather({progress, colors, rest}) {
  const [, , , , sun, rain] = colors;
  const light = rest ? ramp(progress, .43, .88) : ramp(progress, .08, .45);
  const drizzle = rest ? (1 - ramp(progress, .40, .78)) * ramp(progress, .01, .21) : 0;
  return <>
    <g transform={'translate(' + (510 - 72 * light) + ' ' + (135 - 22 * light) + ')'} opacity={light}>
      <circle r="31" fill={sun} opacity=".23" />
      <circle r="30" fill="none" stroke={sun} strokeWidth="3.5" />
      {Array.from({length: 8}, (_, index) => <path key={index} d="M0-43v-13" stroke={sun} strokeWidth="3.5"
        strokeLinecap="round" transform={'rotate(' + (index * 45 + progress * 12) + ')'} />)}
    </g>
    {rest && <g opacity={drizzle}>
      <Ink path="M118 154q-27-7-16-28 9-16 31-13 12-23 33-17 18 4 19 22 34-9 49 13 14 21-15 24Z"
        color={rain} visible={ramp(progress, .01, .23)} />
      {Array.from({length: 9}, (_, index) => {
        const x = 115 + index * 19;
        const y = 172 + (progress * 245 + 32 * index) % 142;
        return <path key={index} d={'M' + x + ' ' + y + 'l-8 18'} stroke={rain} strokeWidth="3" strokeLinecap="round" />;
      })}
    </g>}
  </>;
}

function EndWords({headline, color, progress}) {
  const lines = headline.split(/\s+/).reduce((all, word) => {
    if ((all.at(-1)?.length ?? 0) + word.length + 1 > 29) return [...all, word];
    all[all.length - 1] = (all.at(-1) + ' ' + word).trim();
    return all;
  }, ['']);
  const show = ramp(progress, .50, .79);
  return <g opacity={show} transform={'translate(320 ' + (612 + 18 * (1 - show)) + ')'}>
    <text textAnchor="middle" fill={color} fontSize="27" fontWeight="680">
      {lines.map((line, i) => <tspan key={i} x="0" dy={i ? 33 : 0}>{line}</tspan>)}
    </text>
    <Ink path="M-82 50q78-12 165-3" color={color} visible={ramp(progress, .70, .96)} width={2.2} />
  </g>;
}

export function TreeAnimation({beat, progress, frame, headline, style}) {
  const kind = beat.kind;
  const colors = palette[style] ?? palette.whiteboard;
  const [paper, ink, leaf, wash, sun] = colors;
  const phase = frame / 15;
  const forest = kind === 'tree_forest' || kind === 'tree_stretch';
  const mentor = kind === 'tree_mentor';
  const below = kind === 'tree_roots' || mentor || kind === 'tree_growth';
  const rest = kind === 'tree_rest';
  const growth = kind === 'tree_growth';
  const ending = kind === 'tree_reflection';
  const x = mentor ? 225 : 314;
  const unfolding = ramp(progress, .18, .89);
  const height = kind === 'tree_stretch' ? 1 + .19 * Math.sin(phase * 1.6) : growth ? 1 + .45 * unfolding : 1;
  const draw = ramp(progress, .02, .43);
  return <svg data-story-beat={kind} viewBox="0 0 640 720" width="100%" height="100%" aria-hidden="true"
    style={{display: 'block', backgroundColor: paper, borderRadius: 16}}>
    <Ink path="M58 511Q180 491 319 506T580 506" color={leaf} width={3} visible={ramp(progress, 0, .45)} />
    {forest && <>
      <Tree x={112} size={1.23} phase={phase - .6} draw={ramp(progress, .15, .62)} colors={colors} quiet />
      <Tree x={532} size={1.46} phase={phase + .8} draw={ramp(progress, .26, .74)} colors={colors} quiet />
    </>}
    {kind === 'tree_stretch' && <g opacity={ramp(progress, .19, .56) * (1 - .7 * ramp(progress, .72, 1))}>
      <Ink path="M167 222h78m-20-11 20 11-20 11M485 188h-82m20-11-20 11 20 11"
        color={sun} width={3} visible={unfolding} />
      <path d="M167 228v183m322-215v221" stroke={sun} opacity=".52" strokeWidth="2" strokeDasharray="5 9" />
    </g>}
    {kind === 'tree_stretch' && progress > .74 && progress < .98 && <g
      transform={'translate(' + (166 + 323 * ramp(progress, .74, .98)) + ' 220) rotate(-12)'}>
      <rect x="-18" y="-9" width="36" height="18" rx="6" fill={paper} stroke={leaf} strokeWidth="2.3" />
      <path d="M-14-6v12" stroke={sun} strokeWidth="4" />
    </g>}
    {below && <path d="M58 515Q320 488 580 516V622Q322 678 58 624Z" fill={wash} opacity={.33 * unfolding} />}
    {mentor && <>
      <Tree x={435} size={1.25} phase={phase - 1} draw={ramp(progress, .03, .45)} colors={colors} />
      <Roots x={435} scale={.74} progress={progress} color={leaf} />
      <Ink path="M410 217q-30-38-64-10m34 12q-24-19-46-3" color={sun} width={3} visible={ramp(progress, .29, .57)} />
    </>}
    {below && <Roots x={x} scale={growth ? .99 : .88} progress={progress} color={leaf} />}
    {(rest || growth || ending || kind === 'tree_forest') && <Weather progress={progress} colors={colors} rest={rest} />}
    <Tree x={x} size={ending ? 1.22 : 1.06} height={height} phase={phase} draw={draw} colors={colors}
      expression={rest ? 'resting' : kind === 'tree_stretch' || kind === 'tree_roots' ? 'worried' : 'hopeful'} />
    {growth && [0, 1, 2, 3].map((i) => {
      const open = ramp(progress, .37 + i * .10, .64 + i * .10);
      return <path key={i} d="M-23 6q10-24 25-10Q-3 15-23 6Z" fill={wash} stroke={leaf} strokeWidth="2"
        transform={'translate(' + (222 + i * 65) + ' ' + (301 - 85 * unfolding + (i % 2) * 32) +
          ') rotate(' + (Math.sin(phase + i) * 18) + ') scale(' + open + ')'} />;
    })}
    {ending && <Roots x={x} scale={.54} progress={progress} color={leaf} />}
    {headline && <EndWords headline={headline} color={ink} progress={progress} />}
  </svg>;
}
