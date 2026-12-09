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
 *   - raw HTML nodes (also rewrites script[src] and raw /docs/...md anchor routes
 *     in place via parse5 source offsets without auto-closing partial tags)
 *
 * Only affects absolute paths (/) - relative paths and external URLs are unchanged.
 * Does NOT process HAST element .md links (those are handled by rehype-markdown-links).
 */

import { parseFragment } from 'parse5';
import { visit } from 'unist-util-visit';
import { splitHref } from './lib/url-parts.mjs';

const SRC_TAGS = new Set(['img', 'iframe', 'video', 'source', 'audio']);
const RAW_SRC_TAGS = new Set([...SRC_TAGS, 'script']);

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
    // Handle raw HTML blocks/tags by splicing only modified attribute spans from parse5
    // source locations so standalone opening tags (e.g. `<a href="/start/">`) are never
    // auto-closed into empty elements.
    visit(tree, 'raw', (node) => {
      if (typeof node.value !== 'string') return;
      if (normalizedBase === '/' && !node.value.includes('.md')) return;

      node.value = rewriteRawHtml(node.value);
    });

    visit(tree, 'element', (node) => {
      rewriteElement(node);
    });
  };

  /**
   * Rewrite matching src/href attributes inside a raw HTML snippet in place using
   * parse5 attribute source offsets.
   *
   * @param {string} html
   * @returns {string}
   */
  function rewriteRawHtml(html) {
    const fragment = parseFragment(html, { sourceCodeLocationInfo: true });
    const edits = [];

    collectRawAttributeEdits(fragment, edits);
    if (edits.length === 0) return html;

    // Apply from highest offset to lowest so earlier spans stay valid
    let updated = html;
    for (const edit of edits.sort((a, b) => b.start - a.start)) {
      updated = updated.slice(0, edit.start) + edit.replacement + updated.slice(edit.end);
    }
    return updated;
  }

  function collectRawAttributeEdits(node, edits) {
    if (node.tagName && node.sourceCodeLocation?.attrs) {
      for (const attr of node.attrs || []) {
        const nextValue = computeRawAttributeValue(node.tagName, attr.name, attr.value);
        if (nextValue === null || nextValue === attr.value) continue;

        const loc = node.sourceCodeLocation.attrs[attr.name];
        if (!loc) continue;

        edits.push({
          start: loc.startOffset,
          end: loc.endOffset,
          replacement: `${attr.name}="${escapeHtmlAttr(nextValue)}"`,
        });
      }
    }

    for (const child of node.childNodes || []) {
      collectRawAttributeEdits(child, edits);
    }
  }

  function computeRawAttributeValue(tag, attrName, value) {
    if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//')) {
      return null;
    }

    if (attrName === 'src' && RAW_SRC_TAGS.has(tag)) {
      return prependNormalizedBase(value);
    }

    if (attrName === 'href' && tag === 'link') {
      return prependNormalizedBase(value);
    }

    if (attrName === 'href' && tag === 'a') {
      const { pathname, suffix } = splitHref(value);
      if (pathname.endsWith('.md')) {
        return resolveRawMarkdownDocRoute(pathname, suffix);
      }
      return prependNormalizedBase(value);
    }

    return null;
  }

  function resolveRawMarkdownDocRoute(pathname, suffix) {
    let docPath = pathname.startsWith('/docs/') ? pathname.slice('/docs/'.length) : pathname.slice(1);
    docPath = docPath.replace(/\.md$/, '');
    if (docPath.endsWith('/index') || docPath === 'index') {
      docPath = docPath.slice(0, -'index'.length);
    }
    const route = `${normalizedBase}${docPath.replace(/\/?$/, '/')}`.replaceAll(/\/\/+/g, '/');
    return route + suffix;
  }

  function prependNormalizedBase(value) {
    if (normalizedBase === '/' || value.startsWith(normalizedBase)) {
      return null;
    }
    return normalizedBase + value.slice(1);
  }

  /**
   * Rewrite matching src/href attributes on a single HAST element.
   *
   * @param {object} node - HAST element node
   */
  function rewriteElement(node) {
    const tag = node.tagName;

    // Tags with src attribute
    if (SRC_TAGS.has(tag)) {
      prependBase(node, 'src');
    }

    // Link tags with href attribute (stylesheets, preloads, etc.)
    if (tag === 'link') {
      prependBase(node, 'href');
    }

    // Anchor tags need special handling - skip .md links
    if (tag === 'a' && node.properties?.href) {
      const href = node.properties.href;

      if (typeof href !== 'string') {
        return;
      }

      // Only transform absolute paths starting with / (but not //)
      if (!href.startsWith('/') || href.startsWith('//')) {
        return;
      }

      // Skip if already has the base path
      if (normalizedBase !== '/' && href.startsWith(normalizedBase)) {
        return;
      }

      // Skip .md links - those are handled by rehype-markdown-links
      const { pathname } = splitHref(href);
      if (pathname.endsWith('.md')) {
        return;
      }

      // Prepend base path
      if (normalizedBase !== '/') {
        node.properties.href = normalizedBase + href.slice(1);
      }
    }
  }

  /**
   * Prepend base path to an absolute URL attribute if needed.
   * Skips protocol-relative URLs (//) and paths that already include the base.
   *
   * @param {object} node - HAST element node
   * @param {string} attr - Attribute name ('src' or 'href')
   */
  function prependBase(node, attr) {
    const value = node.properties?.[attr];
    if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//')) {
      return;
    }
    if (normalizedBase !== '/' && !value.startsWith(normalizedBase)) {
      node.properties[attr] = normalizedBase + value.slice(1);
    }
  }
}

function escapeHtmlAttr(value) {
  return value.replaceAll('&', '&amp;').replaceAll('"', '&quot;');
}
