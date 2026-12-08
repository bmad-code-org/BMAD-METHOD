import { fromHtml } from 'hast-util-from-html';
import { toHtml } from 'hast-util-to-html';

/**
 * Set `aria-label` and/or `aria-describedby` on the root `<svg>` element of an
 * authored diagram using HAST in SVG space so camelCase attributes (`viewBox`,
 * `preserveAspectRatio`, `clipPath`, etc.) are preserved and attribute values
 * are properly escaped.
 *
 * @param {string} svg - Raw SVG markup.
 * @param {string | undefined} label - Accessible label override; no-op when omitted or empty.
 * @param {string | undefined} [describedBy] - Element ID to append to `aria-describedby`.
 * @returns {string} Serialized SVG markup.
 */
export function labelDiagramSvg(svg, label, describedBy) {
  if (!label && !describedBy) return svg;

  const tree = fromHtml(svg, { fragment: true, space: 'svg' });
  const rootSvg = tree.children.find((child) => child.type === 'element' && child.tagName === 'svg');
  if (!rootSvg) return svg;

  if (label) {
    rootSvg.properties.ariaLabel = label;
  }

  if (describedBy) {
    const existing = rootSvg.properties.ariaDescribedBy;
    const tokens = Array.isArray(existing)
      ? existing.map(String)
      : existing
        ? String(existing).split(/\s+/).filter(Boolean)
        : [];
    if (!tokens.includes(describedBy)) {
      tokens.push(describedBy);
    }
    rootSvg.properties.ariaDescribedBy = tokens.join(' ');
  }

  return toHtml(tree, { space: 'svg', closeEmptyElements: true });
}
