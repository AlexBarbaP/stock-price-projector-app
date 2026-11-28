/**
 * A design token's current value, read from the CSS variable on the document ("chart-price",
 * "model-trend-channel"). Charts draw on a canvas, which cannot resolve var(), so they read the
 * token here and the colour follows index.css (docs/designs/source/design-system/tokens.json).
 */
export const cssToken = (name: string): string =>
  getComputedStyle(document.documentElement).getPropertyValue(`--${name}`).trim();
