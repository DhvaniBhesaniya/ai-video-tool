import React from 'react';
import {clamp, ramp} from './Artwork.jsx';

const titles = {
  payday: 'Payday', empty_wallet: 'Money left', introduce: '', bills: 'Bills and essentials',
  spending: 'Small purchases', save_first: 'Pay yourself first',
  budget_split: 'Payday budget', savings_growth: 'Savings over time',
};

const themes = {
  stickman: {bg: '#f6f2e8', panel: '#fffdf7', ink: '#17261f', muted: '#5f7063', line: '#e0e7d9', earn: '#168052', spend: '#bf493d', sky: '#a4d2a9'},
  whiteboard: {bg: '#fffdf4', panel: '#fffdf4', ink: '#1a3038', muted: '#566f73', line: '#d2e4dc', earn: '#00796b', spend: '#ad452c', sky: '#b5dbdb'},
  motion_graphics: {bg: '#172847', panel: '#20385b', ink: '#f4f7ff', muted: '#c5d5ec', line: '#344f77', earn: '#6aefaf', spend: '#ff9b91', sky: '#41669d'},
  cinematic: {bg: '#161c23', panel: '#222e32', ink: '#fff3e3', muted: '#c3c7ba', line: '#3a4a49', earn: '#b5dda1', spend: '#efa17e', sky: '#536871'},
};

const formatters = {
  '₹': new Intl.NumberFormat('en-IN'),
  default: new Intl.NumberFormat('en-US'),
};

function money(value, currency) {
  return currency + (formatters[currency] ?? formatters.default).format(value);
}

function Figure({x, y, phase, pose, colors, cinematic}) {
  const bounce = pose === 'excited' ? Math.abs(Math.sin(phase)) * 16 : Math.sin(phase) * 3;
  const raised = pose === 'excited' || pose === 'phone';
  const arm = raised ? -80 + Math.sin(phase) * 14 : -44 + Math.sin(phase) * 7;
  const low = pose === 'worried';
  return <g transform={'translate(' + x + ' ' + (y - bounce) + ')'} stroke={colors.ink}
    fill="none" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round">
    <ellipse cx="0" cy={4 + bounce} rx="40" ry="7" fill={colors.ink} stroke="none" opacity=".14" />
    {cinematic && <path d="M-19-80q19-12 38 0l6 54h-50z" fill={colors.ink} />}
    <path d="M0-88v55l-27 36M0-33 25 3" />
    <path d={pose === 'excited' ? 'M0-74l-27-7-15 ' + (-24 + Math.sin(phase) * 9) : 'M0-74l-25 17-15 21'} />
    <path d={'M0-74l25 12 19 ' + (arm + 62)} />
    {pose === 'phone' && <rect x="37" y={arm - 14} width="20" height="31" rx="4" fill={colors.panel} strokeWidth="4" />}
    <circle cy="-113" r="25" fill={colors.panel} />
    <path d="M-9-117h.1m17 0h.1" strokeWidth="5" />
    <path d={low ? 'M-8-103q8-8 16 0' : 'M-8-108q8 10 16 0'} strokeWidth="3" />
  </g>;
}

function MoneyNote({x, y, angle, colors, currency, opacity = 1}) {
  return <g transform={'translate(' + x + ' ' + y + ') rotate(' + angle + ')'} opacity={opacity}>
    <rect x="-26" y="-13" width="52" height="26" rx="5" fill={colors.earn} />
    <rect x="-21" y="-8" width="42" height="16" rx="3" stroke={colors.panel} fill="none" opacity=".65" />
    <text y="5" fill={colors.panel} textAnchor="middle" fontWeight="800" fontSize="15">{currency || '•'}</text>
  </g>;
}

function Wallet({x, y, open, colors}) {
  return <g transform={'translate(' + x + ' ' + y + ')'} stroke={colors.ink} strokeWidth="3" strokeLinejoin="round">
    <path d="M-71-28 46-48l20 20v69H-71z" fill={colors.line}
      transform={'rotate(' + (-18 * open) + ' -71 -28)'} />
    <rect x="-75" y="-34" width="150" height="84" rx="14" fill={colors.panel} />
    <path d="M73-7H43q-20 0-20 17t20 17h30z" fill={colors.line} />
    <circle cx="45" cy="10" r="4" fill={colors.spend} stroke="none" />
  </g>;
}

function ExpenseIcon({item, colors}) {
  const glyphs = {
    Rent: 'M-10-1 0-9 10-1M-7-2v10H7V-2M-2 8V2h4v6',
    Electricity: 'M2-10-7 2h6l-1 8L7-2H1z',
    Groceries: 'M-9-3H9L6 9H-6zM-5-3l3-6m7 6L2-9',
    Transport: 'M-9-7H9V5H-9zM-9-1H9M-6 5v4m12-4v4',
    'Food delivery': 'M-10-6h20L7 8H-7zM-6-6l4-4h4l4 4M-4 1h8',
    'Online shopping': 'M-8-4H8l2 13h-20zM-4-4q0-10 8 0',
    Subscriptions: 'M-9-6H9V6H-9zM-2-3l5 3-5 3z',
  };
  return <path d={glyphs[item] ?? 'M-8-9H8V9H-8zM-4-3h8m-8 5h6'}
    fill="none" stroke={colors.spend} strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />;
}

function Expenses({beat, progress, colors}) {
  const items = beat.items;
  const number = beat.amounts[0];
  return <>
    <Wallet x={154} y={194} open={progress} colors={colors} />
    {[0, 1, 2].map((index) => {
      const shift = ramp(progress, .08 + index * .15, .65 + index * .12);
      return <MoneyNote key={index} x={155 + 187 * shift} y={148 - 47 * Math.sin(Math.PI * shift) - 13 * index}
        angle={-12 + shift * 52} colors={colors} currency={beat.currency} opacity={1 - ramp(shift, .68, 1)} />;
    })}
    {items.map((item, index) => {
      const show = ramp(progress, .05 + index * .14, .34 + index * .14);
      const y = 89 + index * 48;
      return <g key={item} transform={'translate(' + (348 + 45 * (1 - show)) + ' ' + y + ')'} opacity={show}>
        <rect x="-15" y="-17" width="224" height="35" rx="8" fill={colors.panel} stroke={colors.line} />
        <g transform="translate(8 0)"><ExpenseIcon item={item} colors={colors} /></g>
        <text x="27" y="6" fill={colors.ink} fontSize="17" fontWeight="700">{item}</text>
      </g>;
    })}
    {number != null && <text x={items.length ? 447 : 425} y={items.length ? 286 : 204}
      textAnchor="middle" fontSize={items.length ? 34 : 49} fontWeight="800" fill={colors.spend}>
      −{money(Math.round(number * ramp(progress, .15, .78)), beat.currency)}
    </text>}
    {!items.length && number == null && <text x="418" y="199" textAnchor="middle" fontSize="28"
      fontWeight="750" fill={colors.spend}>{beat.kind === 'spending' ? 'Adds up' : 'Bills due'}</text>}
  </>;
}

function BudgetSplit({beat, progress, colors}) {
  const total = beat.amounts.reduce((sum, amount) => sum + amount, 0);
  return ['Save', 'Necessities', 'Enjoy'].map((label, index) => {
    const value = beat.amounts[index];
    const color = [colors.earn, colors.spend, colors.ink][index];
    const shown = ramp(progress, .07 + index * .25, .43 + index * .25);
    const y = 96 + index * 61;
    return <g key={label} opacity={shown} transform={'translate(80 ' + y + ')'}>
      <text fill={colors.ink} fontSize="21" fontWeight="750">{label}</text>
      <text x="473" textAnchor="end" fill={color} fontSize="24" fontWeight="800">{money(value, beat.currency)}</text>
      <rect y="13" width="473" height="16" rx="8" fill={colors.line} />
      <rect y="13" width={473 * (value / Math.max(total, 1)) * shown} height="16" rx="8" fill={color} />
    </g>;
  });
}

function Savings({beat, progress, colors}) {
  const months = beat.months || 1;
  const amount = beat.amounts[0];
  const growth = clamp((progress - .08) / .84);
  const count = Math.min(months, 12);
  const spacing = 435 / count;
  return <>
    <text x="320" y="132" fill={colors.earn} fontSize="56" textAnchor="middle" fontWeight="850">
      {amount == null ? 'Savings' : money(Math.round(amount * growth), beat.currency)}
    </text>
    <path d="M92 253H550" stroke={colors.line} strokeWidth="2" />
    {Array.from({length: count}, (_, index) => {
      const height = (24 + (index + 1) / count * 74) * ramp(growth, index / count, (index + 1) / count);
      return <rect key={index} x={105 + spacing * index} y={253 - height} width={Math.min(36, spacing * .7)}
        height={height} rx="4" fill={colors.earn} />;
    })}
    {beat.months > 0 && <text x="320" y="283" textAnchor="middle" fill={colors.muted} fontSize="17" fontWeight="700">
      {Math.max(1, Math.ceil(growth * months))} / {months} months
    </text>}
  </>;
}

function Payday({beat, progress, phase, colors, style}) {
  const lost = beat.kind === 'empty_wallet';
  const intro = beat.kind === 'introduce';
  const save = beat.kind === 'save_first';
  const amount = beat.amounts[0];
  const pose = lost ? 'worried' : intro || amount != null ? 'phone' : 'excited';
  const reveal = ramp(progress, 0, .3);
  return <>
    {style !== 'motion_graphics' && <Figure x={181 + 74 * (1 - reveal)} y={263} phase={phase} colors={colors}
      pose={pose} cinematic={style === 'cinematic'} />}
    {save ? <g transform="translate(424 185)" stroke={colors.earn} strokeWidth="4">
      <path d="M-48-38v9q-18 13-18 44v31q66 18 132 0V15q0-31-18-44v-9z" fill={colors.line} />
      <path d="M-53-43H53v14H-53z" fill={colors.panel} />
      <text y="20" textAnchor="middle" stroke="none" fill={colors.ink} fontSize="21" fontWeight="800">Savings</text>
    </g> : lost ? <Wallet x={424} y={188} open={ramp(progress, .12, .66)} colors={colors} />
      : <g transform={'translate(408 ' + (165 + 24 * (1 - reveal)) + ')'} opacity={reveal}>
        <rect x="-113" y="-44" width="226" height="86" rx="17" fill={colors.panel} stroke={colors.line} strokeWidth="3" />
        <text y={amount != null ? -13 : 10} textAnchor="middle" fill={colors.ink}
          fontWeight="780" fontSize={amount != null ? 16 : 29}>{intro ? beat.name : amount != null ? 'Salary received' : 'Payday'}</text>
        {amount != null && <text y="27" fill={colors.earn} textAnchor="middle" fontSize="37" fontWeight="850">
          {money(Math.round(amount * ramp(progress, .12, .76)), beat.currency)}
        </text>}
      </g>}
    {lost && <text x="424" y="206" textAnchor="middle" fontSize="25" fontWeight="800" fill={colors.spend}
      opacity={ramp(progress, .27, .72)}>{money(0, beat.currency)}</text>}
    {!lost && !intro && [0, 1, 2, 3, 4].map((index) => {
      const drop = (progress * 1.1 + index * .19) % 1;
      const move = ramp(progress, .13 + index * .09, .55 + index * .07);
      return <MoneyNote key={index} x={save ? 230 + 190 * move + 7 * index : 91 + index * 48}
        y={save ? 115 - 37 * Math.sin(move * Math.PI) + 72 * move : 58 + drop * 163}
        angle={Math.sin(phase + index) * 23} colors={colors} currency={beat.currency}
        opacity={save ? (1 - ramp(move, .72, 1)) * move : Math.sin(drop * Math.PI) * .85} />;
    })}
  </>;
}

function Railway({kind, progress, colors}) {
  const station = kind === 'station';
  const bridge = kind === 'crossing';
  const wheels = progress * 620;
  return <>
    <rect x="0" y="0" width="640" height="244" fill={colors.sky} />
    <circle cx={535 - 28 * progress} cy="71" r="35" fill="#ffdfa5" opacity=".78" />
    <path d="M-44 189 87 80l53 39 63-61 119 108L448 66l141 88 103-71v153H-44z"
      fill={colors.panel} opacity=".68" transform={'translate(' + (-25 * progress) + ' 0)'} />
    <path d="M0 194q92-70 187-15t237-7q102-42 216 26v115H0z" fill={colors.line} />
    {bridge && <path d="M0 300q178-53 254-28t157 0q85-28 229-8v59H0z" fill={colors.sky} />}
    {station && <g stroke={colors.muted} strokeWidth="4" transform={'translate(' + (-18 * progress) + ' 0)'}>
      <path d="M85 224v-95h232v95z" fill={colors.panel} />
      <path d="m62 129 60-39h158l63 39z" fill={colors.muted} />
      <path d="M118 224v-52h42v52m24-29v-23h37v23zm60 0v-23h37v23z" fill={colors.sky} />
      <path d="M389 223v-84q17-21 42-8" fill="none" />
      <circle cx="426" cy="134" r={6 + 2 * Math.sin(progress * 16)} fill="#ffdfa5" stroke="none" />
    </g>}
    <path d="M0 228H640v15H0z" fill={colors.muted} />
    <path d="M0 248H640M0 257H640" stroke={colors.ink} strokeWidth="3" />
    {Array.from({length: 20}, (_, index) => <path key={index} d="M0 250l-7 11"
      stroke={colors.ink} strokeWidth="3" transform={'translate(' + (index * 35 - (progress * 38 % 35)) + ' 0)'} />)}
    {bridge && <path d="M0 261H640m-580 0q38 0 48 62 13-62 50-62m73 0q38 0 48 62 13-62 50-62m73 0q38 0 48 62 13-62 50-62"
      stroke={colors.muted} strokeWidth="7" fill="none" />}
    {!station && <g transform={'translate(' + (-283 + 930 * progress) + ' 0)'}>
      {[0, 1, 2, 3].map((index) => {
        const steam = (progress * 2.3 + index * .23) % 1;
        return <circle key={index} cx={235 - steam * 81} cy={162 - steam * 56} r={5 + 16 * steam}
          fill={colors.panel} opacity={.65 * (1 - steam)} />;
      })}
      <path d="M2 224v-47h102v47h40v-61h37v26h66v29l14 6z" fill={colors.ink} stroke={colors.panel} strokeWidth="2" />
      <path d="M225 194v-24h17v25M149 159h40M10 195h86m-73-13v13m24-13v13m24-13v13" stroke={colors.earn} strokeWidth="4" />
      <path d="M152 182v-10h19v10z" fill="#ffdfa5" />
      {[26, 81, 153, 195, 232].map((x) => <g key={x} transform={'translate(' + x + ' 226) rotate(' + wheels + ')'}>
        <circle r="13" fill={colors.ink} stroke={colors.panel} strokeWidth="2" />
        <path d="M-8 0H8M0-8V8" stroke={colors.earn} strokeWidth="2" />
      </g>)}
    </g>}
  </>;
}

export function StoryAnimation({beat, style, progress, frame}) {
  const colors = themes[style] ?? themes.stickman;
  const railway = !Object.hasOwn(titles, beat.kind);
  return <svg data-story-beat={beat.kind} viewBox="0 0 640 320" width="100%" height="100%" aria-hidden="true"
    style={{borderRadius: 18, display: 'block'}}>
    <rect width="640" height="320" rx="18" fill={colors.bg} />
    {railway ? <Railway kind={beat.kind} progress={progress} colors={colors} /> : <>
      <path d="M50 62H590M50 298H590" stroke={colors.line} strokeWidth="2" />
      {titles[beat.kind] && <text x="52" y="45" fontWeight="800" fill={colors.ink} fontSize="23">{titles[beat.kind]}</text>}
      {beat.kind === 'budget_split' ? <BudgetSplit beat={beat} progress={progress} colors={colors} />
        : beat.kind === 'savings_growth' ? <Savings beat={beat} progress={progress} colors={colors} />
        : beat.kind === 'bills' || beat.kind === 'spending' ? <Expenses beat={beat} progress={progress} colors={colors} />
        : <Payday beat={beat} progress={progress} phase={frame / 4} colors={colors} style={style} />}
    </>}
  </svg>;
}
