/**
 * Rehype plugin to inline hand-authored SVG diagrams and attach visually hidden
 * lossless plain-text descriptions for screen readers.
 *
 * Transforms:
 *   ![alt](/diagrams/build-run.svg) -> inline contents of src/diagrams/build-run.svg
 *
 * Whenever a matching `<name>.txt` sidecar exists beside an inlined SVG (in
 * `src/diagrams/`) or beside a referenced informative raster/image file (in
 * `public/img/` or `docs/images/`), this plugin injects a visually hidden
 * `<div class="sr-only" id="diagram-desc-<slug>">` linked via `aria-describedby`
 * on the SVG or image element. Sighted visuals stay identical while screen
 * readers receive the full lossless text equivalent.
 *
 * Diagrams that are not hand-authored and have no `.txt` sidecar are left alone.
 */

import { existsSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

import { fromHtml } from 'hast-util-from-html';

import { resolveImageSidecar } from './lib/agent-docs.mjs';

/** Where the authored diagrams live, relative to the Astro site root. */
const DIAGRAM_DIR = 'src/diagrams';

/** Ancestor elements where injecting a block `<div>` would produce invalid HTML. */
const PHRASING_ANCESTOR_TAGS = new Set([
  'a',
  'abbr',
  'b',
  'button',
  'cite',
  'code',
  'del',
  'dt',
  'em',
  'h1',
  'h2',
  'h3',
  'h4',
  'h5',
  'h6',
  'i',
  'ins',
  'kbd',
  'label',
  'mark',
  'p',
  'q',
  's',
  'samp',
  'small',
  'span',
  'strong',
  'sub',
  'summary',
  'sup',
  'time',
  'u',
  'var',
]);

/**
 * Create a rehype plugin that replaces diagram images with inline SVG and
 * attaches `.sr-only` lossless text descriptions from matching `.txt` sidecars.
 *
 * @param {object} options
 * @param {string} options.root - Absolute path to the Astro site root.
 * @param {string} [options.docsRoot] - Optional absolute path to the source docs root.
 * @returns {function} A HAST tree transformer.
 */
export default function rehypeInlineDiagrams(options = {}) {
  const { root, docsRoot } = options;
  const svgCache = new Map();
  const sidecarCache = new Map();

  /**
   * Read a hand-authored SVG diagram and its optional `.txt` sidecar, keyed on
   * both files' modification times so the dev server picks up edits immediately.
   */
  function loadDiagram(name) {
    const svgPath = join(root, DIAGRAM_DIR, `${name}.svg`);
    if (!existsSync(svgPath)) return;

    const txtPath = join(root, DIAGRAM_DIR, `${name}.txt`);
    const hasTxt = existsSync(txtPath);
    const stamp = `${statSync(svgPath).mtimeMs}:${hasTxt ? statSync(txtPath).mtimeMs : 'none'}`;

    const cached = svgCache.get(name);
    if (cached?.stamp === stamp) return cached;

    const sidecarText = hasTxt ? readFileSync(txtPath, 'utf8').trim() : '';
    const entry = {
      stamp,
      svg: readFileSync(svgPath, 'utf8'),
      sidecarText: sidecarText.length > 0 ? sidecarText : undefined,
    };
    svgCache.set(name, entry);
    return entry;
  }

  /**
   * Look up a `.txt` sidecar for an informative non-diagram image (for example
   * under `public/img/` or `docs/images/`), cached by file mtime.
   */
  function loadImageSidecar(src, sourceFilePath) {
    const resolved = resolveImageSidecar(src, {
      siteRoot: root,
      docsRoot,
      sourceFilePath,
    });
    if (!resolved) return;

    const stamp = String(statSync(resolved.sidecarPath).mtimeMs);
    const cached = sidecarCache.get(resolved.sidecarPath);
    if (cached?.stamp === stamp) return cached;

    const entry = {
      stamp,
      slug: resolved.slug,
      text: resolved.text,
    };
    sidecarCache.set(resolved.sidecarPath, entry);
    return entry;
  }

  return (tree, file) => {
    const usedIds = new Map();

    visitElements(tree, [], (node, index, parent, ancestors) => {
      if (node.tagName !== 'img') return;

      const src = node.properties?.src;
      if (typeof src !== 'string') return;

      const diagramMatch = /\/diagrams\/([\w-]+)\.svg$/.exec(src);
      if (diagramMatch) {
        const slug = diagramMatch[1];
        const diagram = loadDiagram(slug);
        if (!diagram) return;

        const fragment = fromHtml(diagram.svg, { fragment: true, space: 'svg' });

        // Carry the markdown alt text through as the accessible name, but only
        // when the diagram does not name itself. hast camel-cases ARIA
        // attributes, so these are `ariaLabelledBy` / `ariaLabel`.
        const svg = fragment.children.find((child) => child.tagName === 'svg');
        if (svg && node.properties.alt && !svg.properties.ariaLabelledBy && !svg.properties.ariaLabel) {
          svg.properties.ariaLabel = node.properties.alt;
        }

        if (!diagram.sidecarText) {
          parent.children.splice(index, 1, ...fragment.children);
          return index + fragment.children.length;
        }

        const descId = allocateDescId(usedIds, slug);
        if (svg) {
          appendAriaDescribedBy(svg, descId);
        }

        return attachWithDescription(parent, ancestors, index, node, fragment.children, descId, diagram.sidecarText);
      }

      // Non-/diagrams/*.svg image: attach sr-only sidecar only when a matching .txt exists.
      const sidecar = loadImageSidecar(src, file?.path);
      if (!sidecar) return;

      const descId = allocateDescId(usedIds, sidecar.slug);
      appendAriaDescribedBy(node, descId);

      return attachWithDescription(parent, ancestors, index, node, [node], descId, sidecar.text);
    });
  };
}

function visitElements(node, ancestors, visitor) {
  if (!Array.isArray(node.children)) return;
  ancestors.push(node);
  for (let i = 0; i < node.children.length; i++) {
    const child = node.children[i];
    if (child?.type !== 'element') continue;
    const nextIndex = visitor(child, i, node, ancestors);
    if (typeof nextIndex === 'number') {
      i = nextIndex - 1;
      continue;
    }
    visitElements(child, ancestors, visitor);
  }
  ancestors.pop();
}

function allocateDescId(usedIds, slug) {
  const base = `diagram-desc-${slug}`;
  const count = (usedIds.get(base) || 0) + 1;
  usedIds.set(base, count);
  return count === 1 ? base : `${base}-${count}`;
}

function appendAriaDescribedBy(element, descId) {
  if (!element.properties) element.properties = {};
  const existing = element.properties.ariaDescribedBy;
  if (!existing) {
    element.properties.ariaDescribedBy = descId;
    return;
  }
  const tokens = Array.isArray(existing) ? existing.map(String) : String(existing).split(/\s+/).filter(Boolean);
  if (!tokens.includes(descId)) {
    tokens.push(descId);
  }
  element.properties.ariaDescribedBy = tokens.join(' ');
}

function attachWithDescription(parent, ancestors, index, originalImg, mediaNodes, descId, sidecarText) {
  const outerAncestors = ancestors.slice(0, -1);
  const hasOuterPhrasingAncestor = outerAncestors.some((el) => el.type === 'element' && PHRASING_ANCESTOR_TAGS.has(el.tagName));

  // Markdown wraps standalone images in `<p>`. Putting `<div class="sr-only">`
  // inside `<p>` is invalid HTML, so upgrade a sole-image `<p>` into `<figure>`.
  if (parent.type === 'element' && parent.tagName === 'p' && !hasOuterPhrasingAncestor && isSoleChildOfParagraph(parent, originalImg)) {
    const descNode = createDescriptionElement('div', descId, sidecarText);
    parent.tagName = 'figure';
    parent.properties = { className: ['bmad-diagram-figure'] };
    parent.children = [...mediaNodes, descNode];
    return parent.children.length;
  }

  // Inline image inside phrasing content (e.g., `<p>`, `<a>`, `<span>`): use `<span>`
  // so browser HTML parsing never splits paragraphs or links.
  const hasPhrasingAncestor = hasOuterPhrasingAncestor || (parent.type === 'element' && PHRASING_ANCESTOR_TAGS.has(parent.tagName));
  const descNode = createDescriptionElement(hasPhrasingAncestor ? 'span' : 'div', descId, sidecarText);
  const replacement = [...mediaNodes, descNode];
  parent.children.splice(index, 1, ...replacement);
  return index + replacement.length;
}

function isSoleChildOfParagraph(parent, targetNode) {
  return parent.children.every((child) => {
    if (child === targetNode) return true;
    return child.type === 'text' && child.value.trim() === '';
  });
}

function createDescriptionElement(tagName, descId, sidecarText) {
  if (tagName === 'span') {
    return {
      type: 'element',
      tagName: 'span',
      properties: { className: ['sr-only'], id: descId },
      children: [{ type: 'text', value: sidecarText }],
    };
  }

  const paragraphs = sidecarText
    .split(/\n{2,}/)
    .map((block) => block.trim())
    .filter(Boolean);

  const children =
    paragraphs.length > 1
      ? paragraphs.map((block) => ({
          type: 'element',
          tagName: 'p',
          properties: {},
          children: [{ type: 'text', value: block }],
        }))
      : [{ type: 'text', value: sidecarText }];

  return {
    type: 'element',
    tagName: 'div',
    properties: { className: ['sr-only'], id: descId },
    children,
  };
}
