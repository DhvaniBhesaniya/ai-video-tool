import React, {useId} from 'react';
import {PropArt, propNames, ramp} from './Artwork.jsx';

const ink = '#f5f5ff';
const muted = '#b2bbd8';
const violet = '#9aafff';
const lime = '#dcfa85';
const panel = '#172344';
const line = '#465881';

function Plot({metric, x, y, width, beat}) {
  const scale = metric.unit === '%' ? 100 : Math.max(metric.start, metric.end);
  const barWidth = width - 76;
  return <g transform={`translate(${x - width / 2} ${y - 143})`}>
    <rect width={width} height="286" rx="32" fill={panel} stroke={line} strokeWidth="2" />
    {[
      {text: 'START', value: metric.start, label: metric.start_label, color: violet},
      {text: 'END', value: metric.end, label: metric.end_label, color: lime},
    ].map(({text, value, label, color}, index) => {
      const progress = ramp(beat, 2 + index * 11, 34 + index * 11);
      return <g key={text} transform={`translate(38 ${44 + index * 124})`}>
        <text x="0" y="18" fill={muted} fontSize="18" letterSpacing="2" fontWeight="700">{text}</text>
        <text x={barWidth} y="27" textAnchor="end" fill={ink} fontSize={label.length > 9 ? 29 : 39} fontWeight="800">{label}</text>
        <rect y="52" width={barWidth} height="22" rx="11" fill="#263657" />
        <rect data-metric-bar={index} y="52" width={barWidth * value / scale * progress} height="22" rx="11" fill={color} />
      </g>;
    })}
  </g>;
}

function Capsule({prop, x, y, beat, color, diameter = 154}) {
  const rise = ramp(beat, 0, 18);
  return <g transform={`translate(${x} ${y + 18 * (1 - rise)})`} opacity={.18 + .82 * rise}>
    <circle r={diameter / 2 + 9} fill="none" stroke={color} opacity=".22" strokeDasharray="2 7" />
    <circle r={diameter / 2} fill={panel} stroke={color} strokeWidth="2" />
    <g stroke={color} strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" fill="none">
      <PropArt name={prop} frame={Math.max(0, beat)} color={color} fill="#223457" />
    </g>
    {propNames[prop] && <text textAnchor="middle" y={diameter / 2 + 38} fill={ink} fontSize="24" fontWeight="650">{propNames[prop]}</text>}
  </g>;
}

function Relationship({scene, x, y, gap, beat}) {
  const compare = scene.action === 'compare';
  const first = scene.prop;
  const second = scene.secondary;
  const from = x - gap + 75;
  const to = x + gap - 87;
  const travel = ramp(beat, 15, 42);
  return <>
    {compare ? <path d={`M${x} ${y - 93}v186`} stroke={line} strokeWidth="2" strokeDasharray="4 7" />
      : <g fill="none" stroke={lime} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round">
        <path d={`M${from} ${y}H${to}`} pathLength="100" strokeDasharray="100" strokeDashoffset={100 * (1 - travel)} />
        <path d="m-11-9 11 9-11 9" transform={`translate(${to} ${y})`} opacity={ramp(travel, .76, 1)} />
        <circle cx={from + (to - from) * travel} cy={y} r="5" fill={lime} />
      </g>}
    <Capsule x={x - gap} y={y} prop={first} beat={beat} color={violet} />
    <Capsule x={x + gap} y={y} prop={second} beat={beat - 15} color={lime} />
  </>;
}

function Sequence({x, y, beat, width}) {
  const cardWidth = (width - 44) / 3;
  return <g transform={`translate(${x - width / 2} ${y + 102})`}>
    {[99, 153, 207].map((height, index) => {
      const growth = ramp(beat, 2 + index * 12, 33 + index * 12);
      const color = index === 2 ? lime : violet;
      return <g key={height} transform={`translate(${index * (cardWidth + 22)} 0)`}>
        <rect x="0" y={-height * growth} width={cardWidth} height={height * growth} rx="15" fill={panel} stroke={color} opacity={.46 + growth * .54} strokeWidth="2.5" />
        <circle cx={cardWidth / 2} cy={-height * growth + 30} r="6" fill={color} opacity={ramp(growth, .65, 1)} />
      </g>;
    })}
  </g>;
}

export function MotionGraphics({scene, progress, vertical}) {
  const grid = useId();
  const w = vertical ? 600 : 800;
  const h = vertical ? 610 : 430;
  const x = w / 2;
  const y = h / 2 - 10;
  const beat = progress * 72;
  const layoutWidth = vertical ? 475 : 540;
  const action = scene.action;
  let content;
  if (scene.metric) {
    content = <Plot metric={scene.metric} x={x} y={y} width={layoutWidth} beat={beat} />;
  } else if (['connect', 'compare'].includes(action) && scene.prop !== 'default' && scene.secondary !== 'default') {
    content = <Relationship scene={scene} x={x} y={y} gap={vertical ? 126 : 172} beat={beat} />;
  } else if (action === 'climb') {
    content = <Sequence x={x} y={y} width={layoutWidth} beat={beat} />;
  } else if (scene.template === 'question_hook' && scene.prop === 'default') {
    content = <text x={x} y={y + 64} fill={lime} stroke="#3c4d57" strokeWidth="1" textAnchor="middle" fontSize={174 + 16 * ramp(beat, 0, 24)} fontWeight="800">?</text>;
  } else {
    const prop = action === 'countdown' ? 'clock' : scene.prop;
    content = <>
      <circle cx={x} cy={y} r="134" fill="none" stroke={violet} strokeWidth="2" strokeDasharray="3 12" opacity=".4" />
      <path d={`M${x} ${y - 132}a132 132 0 1 1-1 0`} fill="none" stroke={lime} strokeWidth="3" strokeLinecap="round" pathLength="100"
        strokeDasharray="25 75" strokeDashoffset={-100 * progress} />
      <Capsule x={x} y={y} prop={prop} beat={beat} color={lime} diameter={174} />
    </>;
  }
  return <svg width="100%" height="100%" viewBox={`0 0 ${w} ${h}`} aria-hidden="true">
    <defs><pattern id={grid} width="28" height="28" patternUnits="userSpaceOnUse">
      <path d="M28 0H0v28" fill="none" stroke="#5f72a8" opacity=".24" />
    </pattern></defs>
    <rect x="4%" y="5%" width="92%" height="90%" rx="34" fill={`url(#${grid})`} />
    {content}
  </svg>;
}
