// Detects the prompt-script format (front matter, ## Scene headings or NARRATION: lines).
export const looksLikePromptScript = (text) => /^\s*---\s*$/m.test(text.split('\n').find((line) => line.trim()) ?? '') ||
  /^\s*#{1,4}\s*(scene|shot|part|beat)\b/im.test(text) || /^\s*\[?\s*(narration|vo|voiceover)\s*:/im.test(text) ||
  /\*\*scene\s+\d+\b/i.test(text) || /^\s*scene\s+\d+\s*\([^)\n]*[-–—][^)\n]*\)/im.test(text) ||
  (/(?:^\s*|\*\*)(title|visual style|creative direction|audio direction|video format)\s*:/im.test(text) && /^\s*scene\s+\d+\b/im.test(text));
