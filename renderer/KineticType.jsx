import React from 'react';
import {clamp, ramp} from './Artwork.jsx';

const colors = {
  question_hook: ['#fef0dd', '#ff905b'],
  comparison: ['#fef0dd', '#ff6da9'],
  steps: ['#fef0dd', '#ffd17a'],
  cause_effect: ['#fef0dd', '#80e2d8'],
  concept_diagram: ['#fef0dd', '#d5b8ff'],
};

const stopwords = new Set(['after', 'before', 'could', 'instead', 'should', 'there', 'these', 'those', 'where', 'which', 'would', 'your']);

function emphasisIndex(words) {
  const number = words.findIndex((word) => /\d/.test(word));
  if (number >= 0) return number;
  return words.reduce((best, word, index) => {
    const clean = word.toLowerCase().replace(/[^\p{L}]/gu, '');
    return clean.length > 3 && !stopwords.has(clean) && (best < 0 || clean.length > words[best].length) ? index : best;
  }, -1);
}

export function KineticType({caption, scene, frame, vertical, style}) {
  const words = caption.text.split(/\s+/);
  const focus = emphasisIndex(words);
  const beat = 24 * clamp((frame - caption.start) / Math.max(1, caption.end - caption.start - 1));
  const [ink, accent] = style === 'whiteboard' ? ['#1c303a', '#176e69']
    : (colors[scene.template] ?? colors.concept_diagram);
  const longest = Math.max(...words.map((word) => word.length));
  // Keep a full caption within the stage even when several words wrap to their own lines.
  const lineBudget = (vertical ? 104 : 30) / Math.max(2, words.length);
  const size = Math.min(vertical ? 17 : 12.5, lineBudget, (vertical ? 143 : 154) / Math.sqrt(caption.text.length), 104 / longest);
  const travel = vertical ? 2 : 1.2;
  const lift = scene.motion === 'highlight' || scene.motion === 'point';
  const slide = scene.motion === 'enter' || scene.motion === 'reveal';
  return <div style={{
    position: 'relative', height: '100%', width: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center',
    alignItems: 'center', color: ink,
  }}>
    <div aria-hidden="true" style={{
      position: 'absolute', width: vertical ? '88%' : '58%', aspectRatio: 1, borderRadius: '50%',
      border: '1px solid #ffffff19', transform: `scale(${.88 + .22 * ramp(beat, 0, 24)})`,
      background: `radial-gradient(ellipse, ${accent}21, transparent 64%)`,
    }} />
    <p data-kinetic-text style={{
      position: 'relative', margin: 0, width: '100%', maxWidth: vertical ? '99%' : '95%', fontSize: `${size}cqw`, lineHeight: 1.01,
      fontFamily: '"Arial Black", "Segoe UI", sans-serif', fontWeight: 900, letterSpacing: '-.045em', textAlign: 'center',
      overflowWrap: 'anywhere', paddingInline: '2%', boxSizing: 'border-box',
    }}>
      {words.map((word, index) => {
        const p = ramp(beat, index * .65, 7 + index * .65);
        const emphasized = index === focus;
        const y = (1 - p) * travel * (lift ? -1 : 1);
        return <React.Fragment key={index}>
          {index > 0 && ' '}
          <span style={{
            display: 'inline-block', maxWidth: '100%', color: emphasized ? accent : ink,
            opacity: .32 + .68 * p,
            transform: slide ? `translateX(${(1 - p) * -travel}cqw)` : `translateY(${y}cqw)`,
            textDecoration: emphasized && scene.motion === 'highlight' ? 'underline' : undefined,
            textUnderlineOffset: '.14em', textDecorationThickness: '.055em',
          }}>{word}</span>
        </React.Fragment>;
      })}
    </p>
    <div aria-hidden="true" style={{
      position: 'relative', width: `${12 + 9 * ramp(beat, 1, 21)}%`, height: '.42cqw',
      marginTop: '2.5cqw', background: accent, borderRadius: '1cqw',
    }} />
  </div>;
}
