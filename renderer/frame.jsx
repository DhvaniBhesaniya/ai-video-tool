import React from 'react';
import {flushSync} from 'react-dom';
import {createRoot} from 'react-dom/client';
import {Video} from './Video.jsx';

const root = createRoot(document.getElementById('root'));
let storyboard;

window.setStoryboard = (plan) => { storyboard = plan; };
window.drawFrame = (frame) => {
  flushSync(() => root.render(<Video plan={storyboard} frame={frame} />));
  const words = document.querySelectorAll('[data-kinetic-text] span');
  if (words.length) {
    return Array.from(words).every((word) => {
      const {top, right, bottom, left} = word.getBoundingClientRect();
      return top >= innerHeight * .085 && bottom <= innerHeight * .84 &&
        left >= innerWidth * .065 && right <= innerWidth * .935;
    });
  }
  const caption = document.querySelector('[data-caption-block]');
  if (!caption) return true;
  const art = document.querySelector('[data-visual]')?.getBoundingClientRect();
  return [caption, ...caption.children].every((element) => {
    const {top, left, right, bottom} = element.getBoundingClientRect();
    return top >= (art?.bottom ?? 0) && left >= innerWidth * .065 && right <= innerWidth * .935 && bottom <= innerHeight * .92;
  });
};
