/**
 * Rehype plugin to prepend base path to absolute URLs
 *
 * Transforms:
 *   /img/foo.png → /BMAD-METHOD/img/foo.png (when base is /BMAD-METHOD/)
 *   /favicon.ico → /BMAD-METHOD/favicon.ico
 *
 * Supported elements:
 *   - img[src], iframe[src], video[src], source[src], audio[src]
 *   - a[href], link[href]
 *
 * Only affects absolute paths (/) - relative paths and external URLs are unchanged.
 * Does NOT process .md links (those are handled by rehype-markdown-links).
 */

import { fromHtml } from 'hast-util-from-html';
import { toHtml } from 'hast-util-to-html';
import { visit } from 'unist-util-visit';
import { splitHref } from './lib/url-parts.mjs';

const SRC_TAGS = new Set(['img', 'iframe', 'video', 'source', 'audio']);

/**
 * Create a rehype plugin that prepends the base path to absolute URLs.
 *
 * @param {Object} options - Plugin options
 * @param {string} options.base - The base path to prepend (e.g., '/BMAD-METHOD/')
 * @returns {function} A HAST tree transformer
 */
export default function rehypeBasePaths(options = {}) {
  const base = options.base || '/';

  // Normalize base: ensure trailing slash so concatenation with path.slice(1) (no leading /)
  // produces correct paths like /BMAD-METHOD/img/foo.png.
  // Note: rehype-markdown-links uses the opposite convention (strips trailing slash) because
  // it concatenates with paths that start with /.
  const normalizedBase = base === '/' ? '/' : base.endsWith('/') ? base : base + '/';

  return (tree) => {
    // Handle raw HTML blocks (inline HTML in markdown that isn't parsed into HAST elements)
    if (normalizedBase !== '/') {
      visit(tree, 'raw', (node) => {
        const fragment = fromHtml(node.value, { fragment: true });
        let changed = false;

        visit(fragment, 'element', (element) => {
          if (rewriteElement(element)) {
            changed = true;
          }
        });

        if (changed) {
          node.value = toHtml(fragment);
        }
      });
    }

    visit(tree, 'element', (node) => {
      rewriteElement(node);
    });
  };

  /**
   * Rewrite matching src/href attributes on a single HAST element.
   *
   * @param {object} node - HAST element node
   * @returns {boolean} True when any attribute was modified
   */
  function rewriteElement(node) {
    const tag = node.tagName;
    let changed = false;

    // Tags with src attribute
    if (SRC_TAGS.has(tag)) {
      changed = prependBase(node, 'src') || changed;
    }

    // Link tags with href attribute (stylesheets, preloads, etc.)
    if (tag === 'link') {
      changed = prependBase(node, 'href') || changed;
    }

    // Anchor tags need special handling - skip .md links
    if (tag === 'a' && node.properties?.href) {
      const href = node.properties.href;

      if (typeof href !== 'string') {
        return changed;
      }

      // Only transform absolute paths starting with / (but not //)
      if (!href.startsWith('/') || href.startsWith('//')) {
        return changed;
      }

      // Skip if already has the base path
      if (normalizedBase !== '/' && href.startsWith(normalizedBase)) {
        return changed;
      }

      // Skip .md links - those are handled by rehype-markdown-links
      const { pathname } = splitHref(href);
      if (pathname.endsWith('.md')) {
        return changed;
      }

      // Prepend base path
      if (normalizedBase !== '/') {
        node.properties.href = normalizedBase + href.slice(1);
        changed = true;
      }
    }

    return changed;
  }

  /**
   * Prepend base path to an absolute URL attribute if needed.
   * Skips protocol-relative URLs (//) and paths that already include the base.
   *
   * @param {object} node - HAST element node
   * @param {string} attr - Attribute name ('src' or 'href')
   * @returns {boolean} True when the attribute was modified
   */
  function prependBase(node, attr) {
    const value = node.properties?.[attr];
    if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//')) {
      return false;
    }
    if (normalizedBase !== '/' && !value.startsWith(normalizedBase)) {
      node.properties[attr] = normalizedBase + value.slice(1);
      return true;
    }
    return false;
  }
}
