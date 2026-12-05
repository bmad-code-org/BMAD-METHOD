import { fromHtml } from 'hast-util-from-html';
import { toHtml } from 'hast-util-to-html';

/**
 * Set `aria-label` on the root `<svg>` element of an authored diagram using HAST
 * in SVG space so camelCase attributes (`viewBox`, `preserveAspectRatio`, `clipPath`,
 * etc.) are preserved and attribute values are properly escaped.
 *
 * @param {string} svg - Raw SVG markup.
 * @param {string | undefined} label - Accessible label override; no-op when omitted or empty.
 * @returns {string} Serialized SVG markup.
 */
export function labelDiagramSvg(svg, label) {
  if (!label) return svg;

  const tree = fromHtml(svg, { fragment: true, space: 'svg' });
  const rootSvg = tree.children.find((child) => child.type === 'element' && child.tagName === 'svg');
  if (!rootSvg) return svg;

  rootSvg.properties.ariaLabel = label;
  return toHtml(tree, { space: 'svg', closeEmptyElements: true });
}
