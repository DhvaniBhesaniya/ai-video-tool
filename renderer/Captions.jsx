import React from 'react';

export const captionLooks = {
  clean: 'Clean', karaoke: 'Karaoke', pop: 'Punch', boxed: 'Boxed', one_word: 'One word', off: 'Off',
};

export function Captions({caption, frame, look, vertical, unit}) {
  if (look === 'off' || !caption) return null;
  const tokens = caption.text.split(/\s+/);
  const starts = caption.word_starts;
  const animated = ['karaoke', 'pop', 'one_word'].includes(look);
  const active = animated && starts ? starts.findLastIndex((start) => start <= frame) : -1;
  const punch = look !== 'clean' && look !== 'boxed';
  const single = look === 'one_word' && active >= 0;
  const groupSize = look === 'pop' ? 3 : 4;
  const groupStart = active >= 0 ? Math.floor(active / groupSize) * groupSize : 0;
  const words = single ? [{word: tokens[active], index: active}] : tokens.map((word, index) => ({word, index}))
    .slice(active >= 0 ? groupStart : 0, active >= 0 ? groupStart + groupSize : tokens.length);
  const characters = words.reduce((total, item) => total + item.word.length + 1, 0);
  const baseSize = punch ? Math.min(single ? 9.4 : 6.4, 194 / Math.max(12, characters)) : Math.min(4.5, 245 / Math.max(1, characters));
  const boxed = look === 'clean' || look === 'boxed';

  return <div data-caption data-caption-look={look} data-caption-timing={starts ? 'measured' : 'phrase'} style={{
    position: 'absolute', left: '8%', right: '8%', bottom: vertical ? '13%' : '10%', display: 'flex', justifyContent: 'center',
  }}>
    <div data-caption-block style={{display: 'flex', justifyContent: 'center', alignItems: 'baseline', flexWrap: 'wrap', maxWidth: '100%',
      fontFamily: punch ? '"Arial Black", "Segoe UI", sans-serif' : '"Segoe UI", Arial, sans-serif',
      fontSize: unit(Math.max(2.35, baseSize)), fontWeight: punch ? 900 : 700, lineHeight: 1.14, textAlign: 'center',
      overflowWrap: 'anywhere', columnGap: '.26em', color: '#fff', borderRadius: unit(1.15),
      background: boxed ? (look === 'boxed' ? '#090911f0' : '#111827da') : undefined,
      padding: boxed ? `${unit(1.3)} ${unit(2.5)}` : undefined,
    }}>
      {words.map(({word, index}) => {
        const selected = index === active;
        return <span key={index} data-caption-active={selected ? 'true' : undefined} style={{
          maxWidth: '100%', color: selected ? (look === 'pop' ? '#b8ff68' : '#ffe35a') : '#fff',
          WebkitTextStroke: punch ? `${unit(.44)} #0a0a10` : undefined, paintOrder: 'stroke fill',
          textShadow: punch ? `${unit(.22)} ${unit(.5)} ${unit(.9)} #000c` : undefined,
          transform: selected && look === 'pop' ? `scale(${1 + .09 * Math.max(0, 1 - (frame - starts[index]) / 4)})` : undefined,
        }}>{punch ? word.toLocaleUpperCase() : word}</span>;
      })}
    </div>
  </div>;
}
