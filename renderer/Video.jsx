import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';

const styles = {
  question_hook: {label: 'Question', color: '#fdc487'},
  character_problem: {label: 'Character', color: '#ffb28f'},
  concept_diagram: {label: 'Concept', color: '#86e0d2'},
  cause_effect: {label: 'Cause and effect', color: '#91d9ef'},
  steps: {label: 'Steps', color: '#acd99d'},
  comparison: {label: 'Comparison', color: '#e0b8ff'},
};

export const templateLabel = (template) => styles[template].label;

function Person({motion, frame, color}) {
  const entrance = Math.min(frame / 16, 1);
  const x = motion === 'enter' ? -26 * (1 - entrance) : 0;
  const tilt = motion === 'think' ? -6 * Math.sin(frame / 17) : 2 * Math.sin(frame / 12);
  const pointing = motion === 'point' || motion === 'reveal';
  const armY = pointing ? 109 - 26 * entrance : 125;

  return <g transform={`translate(${x} 0) rotate(${tilt} 133 133)`}>
    <ellipse cx="132" cy="197" rx="44" ry="9" fill="#111a19" opacity=".65" />
    <g fill="none" stroke="#f4eee1" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round">
      <path d="M132 91v59l-27 39m27-39 27 39M132 104l-26 24" />
      <path d={`M132 105l33 ${armY - 105} 19 ${pointing ? -14 : 7}`} />
      <circle cx="132" cy="68" r="24" fill="#232d29" />
    </g>
    <path d="M125 67h1m13 0h1" stroke={color} strokeWidth="4" strokeLinecap="round" />
  </g>;
}

function Graphic({template, motion, frame, color}) {
  const pulse = .76 + .24 * Math.sin(frame / 14) ** 2;
  const reveal = (index) => Math.max(.2, Math.min(1, (frame - index * 5) / 10));
  let drawing;

  switch (template) {
    case 'question_hook':
      drawing = <text x="254" y="119" textAnchor="middle" fontSize="65" fontWeight="700" stroke="none" fill={color}>?</text>;
      break;
    case 'character_problem':
      drawing = <path d="m219 95 15-22 15 28 19-44 15 38h15" />;
      break;
    case 'cause_effect':
      drawing = <g opacity={pulse}><circle cx="220" cy="98" r="12" /><path d="M238 98h35m-10-8 10 8-10 8" /><circle cx="292" cy="98" r="12" fill={color} /></g>;
      break;
    case 'steps':
      drawing = <g>{[18, 34, 51].map((height, index) => <rect key={height} x={220 + index * 24} y={120 - height} width="15" height={height} rx="3" opacity={reveal(index)} fill={index === 2 ? color : 'none'} />)}</g>;
      break;
    case 'comparison':
      drawing = <g><rect x="216" y="75" width="35" height="43" rx="5" opacity=".5" /><rect x="261" y="75" width="35" height="43" rx="5" opacity={pulse} /><path d="m268 97 6 6 13-13" /></g>;
      break;
    default:
      drawing = <g><path d="m256 86-25 26h50z" opacity=".6" /><circle cx="256" cy="82" r="10" fill={color} /><circle cx="231" cy="112" r="9" fill="#232d29" /><circle cx="281" cy="112" r="9" fill="#232d29" /></g>;
  }

  return <svg viewBox="0 0 400 225" width="100%" height="100%" aria-hidden="true">
    <defs><pattern id="grid" width="16" height="16" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="#9aaa9b" opacity=".15" /></pattern></defs>
    <rect x="64" y="10" width="272" height="204" rx="28" fill="url(#grid)" />
    <circle cx="202" cy="112" r="85" fill="none" stroke={color} opacity=".1" />
    <circle cx="202" cy="112" r="102" fill="none" stroke={color} strokeDasharray="2 7" opacity=".13" />
    <path d="M76 197h247" stroke="#617065" strokeWidth="1" />
    <Person motion={motion} frame={frame} color={color} />
    <g opacity={interpolate(frame, [0, 12], [.28, 1], {extrapolateRight: 'clamp'})}>
      <rect x="199" y="47" width="113" height="95" rx="15" fill="#252d29" stroke={color} strokeOpacity=".48" />
      <g stroke={color} strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round">{drawing}</g>
    </g>
  </svg>;
}

export function Video({plan}) {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const scene = plan.scenes.find(({end}) => frame < end) ?? plan.scenes.at(-1);
  const caption = scene.captions.find(({end}) => frame < end) ?? scene.captions.at(-1);
  const {color} = styles[scene.template];
  const vertical = height > width;
  const unit = Math.min(width, height);

  return <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 42%, #303c34, #1a211e 72%)', color: '#f4eee1', fontFamily: 'Arial, sans-serif'}}>
    <div style={{position: 'absolute', inset: vertical ? '19% -8% 25%' : '7% 8% 21%'}}>
      <Graphic template={scene.template} motion={scene.motion} frame={frame - scene.start} color={color} />
    </div>
    <div style={{position: 'absolute', left: '8%', right: '8%', bottom: vertical ? '13%' : '14%', display: 'flex', justifyContent: 'center', textAlign: 'center'}}>
      <span style={{background: '#111815', padding: `${unit * .018}px ${unit * .031}px`, borderRadius: unit * .016, fontSize: unit * .047, fontWeight: 700, lineHeight: 1.2, overflowWrap: 'anywhere', minWidth: 0}}>
        {caption.text}
      </span>
    </div>
  </AbsoluteFill>;
}
