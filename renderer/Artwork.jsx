import React from 'react';

export const propNames = {
  phone: 'Phone', checklist: 'Tasks', clock: 'Timer', stairs: 'Small steps',
  lightbulb: 'Idea', chart: 'Progress', brain: 'Brain', book: 'Notebook', target: 'Goal',
  plant: 'Growth', battery: 'Energy', reward: 'Reward', cloud: 'Cloud', gear: 'System',
};

export const clamp = (value) => Math.min(1, Math.max(0, value));
export const ease = (value) => 1 - (1 - clamp(value)) ** 3;
export const ramp = (frame, start, end) => ease((frame - start) / (end - start));

export function PropArt({name, frame, color, fill}) {
  const wave = Math.sin(frame / 9);
  switch (name) {
    case 'phone':
      return <>
        <rect x="-27" y="-43" width="54" height="86" rx="12" fill={fill} />
        <path d="M-8-34h16M-6 35H6" />
        <path d={`M-15 ${wave * 7 - 10}h30m-30 10h21m-21 10h26`} opacity=".72" />
      </>;
    case 'checklist':
      return <>
        <rect x="-34" y="-37" width="68" height="79" rx="10" fill={fill} />
        <path d="M-15-33v-8h30v8" />
        {[-16, 4, 24].map((y, index) => <g key={y} transform={`translate(0 ${y})`}>
          <path d="M-3 0h24" opacity=".52" />
          <path d="m-23 0 4 4 8-9" opacity={.20 + .8 * ramp(frame, index * 7, index * 7 + 6)} />
        </g>)}
      </>;
    case 'clock':
      return <>
        <circle r="38" fill={fill} /><path d="M-7-43H7M0-43v6M0 31v-4M-31 0h4m54 0h4" />
        <path d="M0 1v-24" transform={`rotate(${frame * 3.4})`} /><path d="M0 0l14 8" /><circle r="3" fill={color} />
      </>;
    case 'stairs':
      return <path d="M-42 34h28V14h23V-9h24v-25h12v68z" fill={fill} />;
    case 'lightbulb':
      return <><path d="M-13 21v-7C-13 6-29 0-29-17a29 29 0 0 1 58 0c0 17-16 23-16 31v7z" fill={fill} /><path d="M-11 31h22m-16 9H5m-20-57 15 15 15-15M0-2v22" /></>;
    case 'chart':
      return <><path d="M-40-32v68h82" />{[20, 39, 62].map((height, index) => {
        const growth = Math.max(3, height * ramp(frame, index * 5, index * 5 + 17));
        return <rect key={height} x={-28 + index * 25} y={32 - growth} width="14" height={growth} rx="3" fill={index === 2 ? color : fill} />;
      })}</>;
    case 'brain':
      return <><path d="M0 27c-9 13-29 6-29-9-19-4-21-29-6-36 0-18 24-23 35-10 11-13 35-8 35 10 15 7 13 32-6 36 0 15-20 22-29 9z" fill={fill} /><path d="M0-28v55m-29-45q11-1 14 10m-14 26q2-10 12-13m52-23q-11-1-14 10m8 26q-2-10-12-13" /></>;
    case 'book':
      return <><path d="M0-25q-15-12-40-5v54q25-7 40 6 15-13 40-6v-54q-25-7-40 5z" fill={fill} /><path d="M0-25v54M-30-17q15-3 21 3m-21 9q15-3 21 3m18-12q9-6 21-3M9-2q9-6 21-3" /></>;
    case 'target':
      return <><circle r="37" fill={fill} /><circle r="23" /><circle r="9" /><path d="M1-1l38-37m-15 4 15-4-3 15" /></>;
    case 'plant':
      return <><path d="M-29 24h58l-9 18h-40z" fill={fill} /><g transform={`translate(0 24) scale(1 ${.4 + .6 * ramp(frame, 0, 24)})`}><path d="M0 0v-49m0 29q-29-1-30-22 25-2 30 20m0-10q28 0 30-22-25-1-30 21" fill={fill} /></g></>;
    case 'battery':
      return <><rect x="-41" y="-22" width="75" height="44" rx="9" fill={fill} /><path d="M35-8h9V8h-9" /><path d="m0-16-14 18H-2l-2 14L12-3H0z" fill={color} stroke="none" /></>;
    case 'reward':
      return <><path d="M-36-15h72v52h-72zM-42-26h84v16h-84z" fill={fill} /><path d="M0-26c-33-4-22-29-8-17l8 17c33-4 22-29 8-17l-8 17v63" /></>;
    case 'cloud':
      return <><path d="M-29 13a16 16 0 0 1-4-31 23 23 0 0 1 44-2 17 17 0 1 1 14 33z" fill={fill} /><path d={`M-27 ${23 + wave * 4}l-6 11m24-11-6 11m24-11-6 11m24-11-6 11`} /></>;
    case 'gear':
      return <g transform={`rotate(${frame * 1.4})`}><circle r="29" fill={fill} /><circle r="10" />{Array.from({length: 8}, (_, index) => <path key={index} d="M-6-28v-10H6v10" transform={`rotate(${index * 45})`} />)}</g>;
    default:
      return <><path d="M-32-26-4-39 32-17 29 22 0 38-33 17z" fill={fill} /><path d="m-32-26 31 23 33-14M-1-3 0 38" /></>;
  }
}

export function Character({frame, x, y, scale = 1, pose = 'point', ink, accent, fill}) {
  const stride = pose === 'walk' ? 12 * Math.sin(frame / 4) : 0;
  const head = pose === 'scroll' ? 8 : 0;
  const hand = pose === 'scroll' ? [34, -58 + 5 * Math.sin(frame / 4)] : pose === 'think' ? [23, -87] : [47, -74 - 9 * Math.sin(frame / 12)];
  return <g transform={`translate(${x} ${y - Math.abs(stride) * .22}) scale(${scale})`}>
    <ellipse cy="1" rx="44" ry="8" fill={ink} opacity=".12" />
    <g fill="none" stroke={ink} strokeWidth="5.5" strokeLinecap="round" strokeLinejoin="round">
      <path d={`M0-78v42L${-25 + stride} -2m${25 - stride}-34L${26 - stride} -2M-1-68l-21 14-11 24M1-68l21 10L${hand.join(' ')}`} />
      <circle cx={head} cy="-104" r="24" fill={fill} />
      <path d={`M${head - 8}-106h1m14 0h1`} stroke={accent} strokeWidth="4" />
      <path d={`M${head - 6}-96q6 ${pose === 'think' ? '-4' : '7'} 13 0`} strokeWidth="2.5" />
    </g>
  </g>;
}
