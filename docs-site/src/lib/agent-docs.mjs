/**
 * Shared helpers for the Dual HTML + Lossless Plain-Text docs pipeline.
 *
 * Used by:
 * - src/rehype-inline-diagrams.js (sidecar lookup for HTML aria-describedby / sr-only)
 * - src/integrations/agent-text.js (dist/**\/*.md twin and dist/docs-index.txt generation)
 * - src/components/Head.astro & PageTitle.astro (canonical .md twin and index URLs)
 * - scripts/check-agent-docs.mjs (end-to-end verification)
 */

import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import yaml from 'yaml';

import { SECTION_LABELS } from '../sidebar.mjs';
import { isExternalHref, splitHref } from './url-parts.mjs';

const KNOWN_HTML_TAGS = new Set([
  'a',
  'abbr',
  'article',
  'aside',
  'audio',
  'b',
  'blockquote',
  'br',
  'button',
  'caption',
  'cite',
  'code',
  'col',
  'colgroup',
  'dd',
  'del',
  'details',
  'dfn',
  'div',
  'dl',
  'dt',
  'em',
  'figcaption',
  'figure',
  'footer',
  'h1',
  'h2',
  'h3',
  'h4',
  'h5',
  'h6',
  'header',
  'hr',
  'i',
  'iframe',
  'img',
  'ins',
  'kbd',
  'li',
  'main',
  'mark',
  'nav',
  'ol',
  'p',
  'picture',
  'pre',
  'q',
  's',
  'samp',
  'section',
  'small',
  'source',
  'span',
  'strong',
  'sub',
  'summary',
  'sup',
  'svg',
  'table',
  'tbody',
  'td',
  'tfoot',
  'th',
  'thead',
  'time',
  'tr',
  'u',
  'ul',
  'var',
  'video',
]);

/**
 * Normalize a site base path so it always starts and ends with `/`.
 *
 * @param {string} [base='/']
 * @returns {string}
 */
export function normalizeBasePath(base = '/') {
  if (!base || base === '/') return '/';
  const withLeading = base.startsWith('/') ? base : `/${base}`;
  return withLeading.endsWith('/') ? withLeading : `${withLeading}/`;
}

/**
 * Return true when an entry ID represents a real documentation content page
 * (not the 404 page and not an underscore-prefixed helper document).
 *
 * @param {string} entryId
 * @returns {boolean}
 */
export function isDocPageId(entryId) {
  const clean = String(entryId ?? '').replaceAll(/^\/+|\/+$/g, '');
  if (clean === '404' || clean.endsWith('/404')) return false;
  return clean.split('/').every((segment) => !segment.startsWith('_'));
}

/**
 * Compute the relative `.md` twin file path inside `dist/` for a doc route or entry ID.
 *
 * Examples:
 *   "" | "index" | "/"          -> "index.md"
 *   "start/how-bmad-works"      -> "start/how-bmad-works.md"
 *   "/start/how-bmad-works/"    -> "start/how-bmad-works.md"
 *
 * @param {string} entryId
 * @returns {string}
 */
export function getMarkdownTwinRelativePath(entryId) {
  const clean = String(entryId ?? '')
    .replaceAll(/^\/+|\/+$/g, '')
    .replace(/\.mdx?$/i, '')
    .replace(/\/index$/i, '');
  if (!clean || clean === 'index') return 'index.md';
  return `${clean}.md`;
}

/**
 * Compute the site-relative href to a doc page's `.md` twin.
 *
 * @param {string} entryId
 * @param {string} [baseUrl='/']
 * @returns {string}
 */
export function getMarkdownTwinHref(entryId, baseUrl = '/') {
  return `${normalizeBasePath(baseUrl)}${getMarkdownTwinRelativePath(entryId)}`;
}

/**
 * Compute the site-relative href to `docs-index.txt`.
 *
 * @param {string} [baseUrl='/']
 * @returns {string}
 */
export function getDocsIndexHref(baseUrl = '/') {
  return `${normalizeBasePath(baseUrl)}docs-index.txt`;
}

/**
 * Resolve an image or diagram `src` to its matching lossless `.txt` sidecar, if one exists.
 *
 * Checks:
 *   1. Hand-authored SVG diagrams under `src/diagrams/<name>.txt`
 *   2. Informative images under `public/img/<name>.txt`
 *   3. Informative images under `docs/images/<name>.txt` (or `public/images/<name>.txt`)
 *   4. Relative image paths resolved from `sourceFilePath`
 *
 * @param {string} src
 * @param {object} options
 * @param {string} options.siteRoot - Absolute path to `docs-site/`.
 * @param {string} [options.docsRoot] - Absolute path to `docs/`.
 * @param {string} [options.sourceFilePath] - Absolute path to the markdown file referencing `src`.
 * @returns {{ slug: string, sidecarPath: string, text: string } | undefined}
 */
export function resolveImageSidecar(src, options = {}) {
  if (typeof src !== 'string') return;
  const trimmed = src.trim();
  if (!trimmed || trimmed.startsWith('#') || isExternalHref(trimmed)) return;

  const { pathname: cleanSrc } = splitHref(trimmed);
  if (!cleanSrc) return;

  const { siteRoot, docsRoot, sourceFilePath } = options;
  const resolvedDocsRoot = docsRoot || (siteRoot ? path.resolve(siteRoot, '..', 'docs') : undefined);
  const candidates = [];

  const diagramMatch = /(?:^|\/)diagrams\/([\w-]+)\.svg$/i.exec(cleanSrc);
  if (diagramMatch && siteRoot) {
    const slug = diagramMatch[1];
    candidates.push({ slug, sidecarPath: path.join(siteRoot, 'src', 'diagrams', `${slug}.txt`) });
  }

  const publicImgMatch = /(?:^|\/)img\/(.+)\.[a-z0-9]+$/i.exec(cleanSrc);
  if (publicImgMatch && siteRoot) {
    const relNoExt = publicImgMatch[1];
    candidates.push({
      slug: toSlug(path.basename(relNoExt)),
      sidecarPath: path.join(siteRoot, 'public', 'img', `${relNoExt}.txt`),
    });
  }

  const docsImagesMatch = /(?:^|\/)(?:docs\/)?images\/(.+)\.[a-z0-9]+$/i.exec(cleanSrc);
  if (docsImagesMatch) {
    const relNoExt = docsImagesMatch[1];
    const slug = toSlug(path.basename(relNoExt));
    if (resolvedDocsRoot) {
      candidates.push({ slug, sidecarPath: path.join(resolvedDocsRoot, 'images', `${relNoExt}.txt`) });
    }
    if (siteRoot) {
      candidates.push({ slug, sidecarPath: path.join(siteRoot, 'public', 'images', `${relNoExt}.txt`) });
    }
  }

  if (sourceFilePath && !cleanSrc.startsWith('/')) {
    const resolvedImage = path.resolve(path.dirname(sourceFilePath), cleanSrc);
    const sidecarPath = resolvedImage.replace(/\.[^./\\]+$/, '.txt');
    if (sidecarPath !== resolvedImage) {
      const slug = toSlug(path.basename(resolvedImage, path.extname(resolvedImage)));
      candidates.push({ slug, sidecarPath });
    }
  }

  for (const candidate of candidates) {
    if (!existsSync(candidate.sidecarPath)) continue;
    const text = readFileSync(candidate.sidecarPath, 'utf8').trim();
    if (text.length > 0) {
      return { ...candidate, text };
    }
  }

  return;
}

/**
 * Parse Starlight YAML frontmatter using the `yaml` package.
 *
 * @param {string} raw
 * @returns {{ data: Record<string, any>, body: string }}
 */
export function parseFrontmatter(raw) {
  const normalized = String(raw ?? '')
    .replace(/^\uFEFF/, '')
    .replaceAll('\r\n', '\n');
  const match = /^---[ \t]*\n([\s\S]*?)\n---[ \t]*(?:\n|$)/.exec(normalized);
  if (!match) {
    return { data: {}, body: normalized };
  }

  const parsed = yaml.parse(match[1]);
  const data = parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {};
  const body = normalized.slice(match[0].length);
  return { data, body };
}

/**
 * Convert a source documentation Markdown/MDX document into a clean, lossless,
 * token-efficient plain-text Markdown twin suitable for AI agents and screen readers.
 *
 * @param {string} raw
 * @param {object} options
 * @param {string} options.siteRoot - Absolute path to `docs-site/`.
 * @param {string} options.docsRoot - Absolute path to `docs/`.
 * @param {string} options.sourceFilePath - Absolute path to the source doc file.
 * @param {string} options.entryId - Normalized doc entry ID (e.g., '' or 'start/how-bmad-works').
 * @param {string} [options.basePath='/'] - Site base path.
 * @param {string} [options.siteOrigin=''] - Site origin (e.g., 'https://docs.bmad-method.org').
 * @returns {{ title: string, description: string, draft: boolean, tags: string[], contributor: string, validated: string, markdown: string }}
 */
export function convertDocToAgentMarkdown(raw, options) {
  const { siteRoot, docsRoot, sourceFilePath, entryId, basePath = '/', siteOrigin = '' } = options;
  const { data, body } = parseFrontmatter(raw);

  const normalizedBase = normalizeBasePath(basePath);
  const title = data.title || data.hero?.title || deriveTitleFromEntryId(entryId);
  const description = data.description || '';
  const draft = Boolean(data.draft);
  const tags = Array.isArray(data.tags) ? data.tags.map(String).filter(Boolean) : [];
  const contributor = data.contributor ? String(data.contributor) : '';
  const validated = data.validated ? String(data.validated) : '';

  const htmlRel = entryId ? `${entryId}/` : '';
  const htmlPath = `${normalizedBase}${htmlRel}`;
  const canonicalUrl = siteOrigin ? `${siteOrigin.replace(/\/$/, '')}${htmlPath}` : htmlPath;

  const headerLines = [`# ${title}`];
  if (description) {
    headerLines.push('', `> ${description}`);
  }
  if (data.hero?.title && data.hero.title !== title) {
    headerLines.push('', `**${data.hero.title}**`);
  }
  if (data.hero?.tagline && data.hero.tagline !== description) {
    headerLines.push('', data.hero.tagline);
  }
  if (Array.isArray(data.hero?.actions) && data.hero.actions.length > 0) {
    const actionLinks = data.hero.actions
      .filter((action) => action && typeof action === 'object' && action.text && action.link)
      .map((action) => {
        const resolved = resolveInternalLinkHref(String(action.link), {
          docsRoot,
          sourceFilePath,
          basePath: normalizedBase,
        });
        return `- [${String(action.text).trim()}](${resolved})`;
      });
    if (actionLinks.length > 0) {
      headerLines.push('', ...actionLinks);
    }
  }
  headerLines.push('', `Source: ${canonicalUrl}`);

  const metaParts = [];
  if (validated) metaParts.push(`Validated: ${validated}`);
  if (contributor) metaParts.push(`Contributor: ${contributor}`);
  if (tags.length > 0) metaParts.push(`Tags: ${tags.join(', ')}`);
  if (metaParts.length > 0) {
    headerLines.push(metaParts.join(' | '));
  }

  const transformedBody = transformMarkdownBody(body, {
    siteRoot,
    docsRoot,
    sourceFilePath,
    basePath: normalizedBase,
  });

  const header = headerLines
    .join('\n')
    .replaceAll(/\n{3,}/g, '\n\n')
    .trim();
  const markdown = transformedBody ? `${header}\n\n${transformedBody}\n` : `${header}\n`;
  return { title, description, draft, tags, contributor, validated, markdown };
}

/**
 * Strip fenced code blocks and inline code spans from Markdown so leak checks
 * inspect prose without rejecting literal code examples (such as `` `<svg>` ``).
 *
 * @param {string} markdown
 * @returns {string}
 */
export function stripMarkdownCode(markdown) {
  const codeBlocks = [];
  let text = protectFencedCodeBlocks(String(markdown || '').replaceAll(/\r\n?/g, '\n'), codeBlocks);
  const inlineCode = [];
  text = protectInlineCode(text, inlineCode);
  return text.replaceAll(/@@BMAD_(?:CODEBLOCK|INLINECODE)_\d+@@/g, '');
}

/**
 * Format a clean plain-text Markdown catalog section listing all pro tips for `dist/tips.md`.
 *
 * @param {Array<{ title: string, description: string, mdHref: string, validated?: string, contributor?: string, tags?: string[] }>} tips
 * @returns {string}
 */
export function buildTipsCatalogMarkdown(tips) {
  if (!tips || tips.length === 0) return '';

  const lines = [`## All Pro Tips (${tips.length})`];
  for (const tip of tips) {
    lines.push('', `### [${tip.title}](${tip.mdHref})`);
    const meta = [];
    if (tip.validated) meta.push(`Validated: ${tip.validated}`);
    if (tip.contributor) meta.push(`Contributor: ${tip.contributor}`);
    if (tip.tags?.length) meta.push(`Tags: ${tip.tags.join(', ')}`);
    if (meta.length > 0) lines.push('', meta.join(' | '));
    if (tip.description) lines.push('', tip.description);
  }
  return lines.join('\n');
}

/**
 * Order Pro Tip records according to the shared Starlight `SIDEBAR` order,
 * falling back alphabetically for any tip not explicitly listed in `SIDEBAR`.
 *
 * @template T
 * @param {T[]} tips
 * @param {Array<object>} [sidebar=[]]
 * @param {(tip: T) => string} [getId]
 * @returns {T[]}
 */
export function orderTipsBySidebar(tips, sidebar = [], getId = (tip) => tip.entryId) {
  const order = new Map();
  let pos = 0;

  function scan(items) {
    for (const item of items || []) {
      if (typeof item === 'string' && item.startsWith('tips/')) {
        order.set(item, pos++);
      } else if (item?.slug?.startsWith('tips/')) {
        order.set(item.slug, pos++);
      } else if (Array.isArray(item?.items)) {
        scan(item.items);
      }
    }
  }

  for (const group of sidebar || []) {
    scan(group.items);
  }

  return [...tips].sort((a, b) => {
    const aId = getId(a);
    const bId = getId(b);
    const ai = order.has(aId) ? order.get(aId) : Number.MAX_SAFE_INTEGER;
    const bi = order.has(bId) ? order.get(bId) : Number.MAX_SAFE_INTEGER;
    return ai === bi ? aId.localeCompare(bId) : ai - bi;
  });
}

/**
 * Build the plain-text `docs-index.txt` listing every doc page's `.md` URL, title, and description.
 *
 * @param {Array<{ entryId: string, title: string, description: string, mdHref: string }>} pages
 * @param {object} options
 * @param {Array<object>} [options.sidebar=[]] - Starlight sidebar configuration.
 * @param {string} [options.siteUrl=''] - Deployed site URL.
 * @returns {string}
 */
export function buildDocsIndex(pages, options = {}) {
  const { sidebar = [], siteUrl = '' } = options;
  const pageById = new Map(pages.map((page) => [page.entryId, page]));
  const placed = new Set();
  const sections = [];

  for (const group of sidebar) {
    const sectionPages = [];
    collectSidebarPages(group.items || [], pageById, placed, sectionPages);
    if (sectionPages.length > 0) {
      sections.push({ label: group.label || 'Documentation', pages: sectionPages });
    }
  }

  // Group any remaining built pages not explicitly matched by sidebar groups
  const remainingByPrefix = new Map();
  for (const page of pages) {
    if (placed.has(page.entryId)) continue;
    const prefix = page.entryId.includes('/') ? page.entryId.split('/')[0] : '';
    const label = SECTION_LABELS[prefix] || (prefix ? titleCase(prefix) : 'General');
    if (!remainingByPrefix.has(label)) remainingByPrefix.set(label, []);
    remainingByPrefix.get(label).push(page);
  }

  for (const [label, list] of [...remainingByPrefix].sort((a, b) => a[0].localeCompare(b[0]))) {
    list.sort((a, b) => a.entryId.localeCompare(b.entryId));
    sections.push({ label, pages: list });
  }

  const lines = ['# BMad Method Documentation - Plain-Text Index', ''];
  if (siteUrl) {
    const origin = extractSiteOrigin(siteUrl);
    lines.push(`Base URL: ${origin}`);
  }
  lines.push(
    `Pages: ${pages.length}`,
    'Format: Every documentation page is published as clean plain-text Markdown (.md) with inline text diagrams.',
  );

  for (const section of sections) {
    lines.push('', `## ${section.label}`, '');
    for (const page of section.pages) {
      const desc = page.description ? `: ${page.description}` : '';
      lines.push(`- [${page.title}](${page.mdHref})${desc}`);
    }
  }

  return `${lines.join('\n')}\n`;
}

// ---------------------------------------------------------------------------
// Internal helpers (defined top-to-bottom in call order)
// ---------------------------------------------------------------------------

function toSlug(name) {
  return String(name)
    .toLowerCase()
    .replaceAll(/[^a-z0-9-]+/g, '-')
    .replaceAll(/^-+|-+$/g, '');
}

function deriveTitleFromEntryId(entryId) {
  if (!entryId) return 'BMad Method';
  const last = entryId.split('/').pop() || entryId;
  return titleCase(last);
}

function titleCase(slug) {
  return slug
    .split('-')
    .filter(Boolean)
    .map((word) => word[0].toUpperCase() + word.slice(1))
    .join(' ');
}

function transformMarkdownBody(body, context) {
  // 1. Flatten :::note / :::tip / :::caution / :::danger directives (code-fence aware)
  let text = flattenStarlightDirectives(body);

  // 2. Protect fenced code blocks and inline code spans before any HTML/JSX/link transforms
  const codeBlocks = [];
  text = protectFencedCodeBlocks(text, codeBlocks);

  const inlineCode = [];
  text = protectInlineCode(text, inlineCode);

  // 3. Strip top-level MDX import / export statements (single-line and multi-line)
  text = text.replaceAll(/^[ \t]*import\s+[\s\S]*?\s+from\s+['"][^'"]+['"];?[ \t]*$/gm, '');
  text = text.replaceAll(/^[ \t]*(?:import|export)\s+[^\n]+;?[ \t]*$/gm, '');

  // 4. Strip raw <svg>...</svg> blocks and HTML comments completely
  text = text.replaceAll(/<svg\b[\s\S]*?<\/svg>/gi, '');
  text = text.replaceAll(/<!--[\s\S]*?-->/g, '');

  // 5. Flatten Starlight MDX components and HTML <details>/<summary>
  text = flattenStarlightComponents(text, context);

  // 6. Replace markdown image references and HTML <img> tags with sidecar .txt or alt text
  text = replaceImagesWithSidecars(text, context);

  // 7. Strip residual HTML tags (converting <a href> to markdown links and <br> safely)
  text = stripResidualHtml(text);

  // 8. Rewrite internal doc links (.md, .mdx, and internal routes) to canonical .md twin URLs
  text = rewriteInternalMarkdownLinks(text, context);

  // 9. Normalize prose trailing whitespace and excessive blank lines before
  //    restoring code tokens so code examples keep exact whitespace/blank lines
  text = text
    .split('\n')
    .map((line) => line.replaceAll(/[ \t]+$/g, ''))
    .join('\n')
    .replaceAll(/\n{3,}/g, '\n\n')
    .trim();

  // 10. Restore inline code and fenced code blocks
  text = restoreTokens(text, inlineCode, 'INLINECODE');
  text = restoreTokens(text, codeBlocks, 'CODEBLOCK');

  return text;
}

function extractSiteOrigin(siteUrl) {
  try {
    return new URL(siteUrl).origin;
  } catch {
    return siteUrl.replace(/\/$/, '');
  }
}

function flattenStarlightDirectives(input) {
  const lines = input.split('\n');
  const output = [];
  let inCodeFence = false;
  let codeFenceMarker = '';

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];

    const fenceMatch = /^([ \t]*)(`{3,}|~{3,})(.*)$/.exec(line);
    if (fenceMatch) {
      const marker = fenceMatch[2];
      const trailing = fenceMatch[3];
      if (!inCodeFence) {
        inCodeFence = true;
        codeFenceMarker = marker[0].repeat(marker.length);
      } else if (marker[0] === codeFenceMarker[0] && marker.length >= codeFenceMarker.length && trailing.trim() === '') {
        inCodeFence = false;
        codeFenceMarker = '';
      }
      output.push(line);
      continue;
    }

    if (inCodeFence) {
      output.push(line);
      continue;
    }

    const openMatch = /^(:{3,})(note|tip|caution|danger)(?:\[([^\]]*)\])?\s*$/i.exec(line.trim());
    if (!openMatch) {
      output.push(line);
      continue;
    }

    const colons = openMatch[1].length;
    const type = openMatch[2].toUpperCase();
    const customTitle = openMatch[3]?.trim() || '';
    const inner = [];
    let nestedFence = false;
    let nestedMarker = '';

    for (let j = i + 1; j < lines.length; j++) {
      const innerLine = lines[j];
      const innerFence = /^([ \t]*)(`{3,}|~{3,})(.*)$/.exec(innerLine);
      if (innerFence) {
        const marker = innerFence[2];
        const trailing = innerFence[3];
        if (!nestedFence) {
          nestedFence = true;
          nestedMarker = marker[0].repeat(marker.length);
        } else if (marker[0] === nestedMarker[0] && marker.length >= nestedMarker.length && trailing.trim() === '') {
          nestedFence = false;
          nestedMarker = '';
        }
        inner.push(innerLine);
        continue;
      }

      if (!nestedFence && new RegExp(String.raw`^:{${colons},}\s*$`).test(innerLine.trim())) {
        i = j;
        break;
      }

      inner.push(innerLine);
      if (j === lines.length - 1) {
        i = j;
      }
    }

    output.push(...formatCalloutLines(type, customTitle, inner));
  }

  return output.join('\n');
}

function formatCalloutLines(type, title, innerLines) {
  const label = type === 'DANGER' ? 'WARNING' : type;
  const heading = title ? `> [!${label}] ${title}` : `> [!${label}]`;
  const trimmedInner = innerLines.join('\n').trim().split('\n');
  const result = [heading];

  if (trimmedInner.length > 0 && !(trimmedInner.length === 1 && trimmedInner[0] === '')) {
    result.push('>');
    for (const line of trimmedInner) {
      result.push(line.trim() === '' ? '>' : `> ${line}`);
    }
  }
  return result;
}

function protectFencedCodeBlocks(input, store) {
  const lines = input.split('\n');
  const out = [];
  let inFence = false;
  let fencePrefix = '';
  let fenceChar = '';
  let fenceLen = 0;
  let buffer = [];

  for (const line of lines) {
    if (inFence) {
      buffer.push(line);
      const stripped = fencePrefix.includes('>') ? line.replace(/^(?:>\s*)+/, '') : line;
      const closeRe = new RegExp(String.raw`^[ \t]*${fenceChar}{${fenceLen},}[ \t]*$`);
      if (closeRe.test(stripped)) {
        const token = `@@BMAD_CODEBLOCK_${store.length}@@`;
        store.push(buffer.join('\n'));
        out.push(token);
        inFence = false;
        buffer = [];
      }
    } else {
      // Allow optional blockquote prefix (> ) before opening code fence
      const open = /^((?:>\s*)*[ \t]*)(`{3,}|~{3,})(.*)$/.exec(line);
      if (open) {
        inFence = true;
        fencePrefix = open[1];
        fenceChar = open[2][0];
        fenceLen = open[2].length;
        // Strip Expressive Code visual-only fence hints like `wrap`
        const info = open[3].replaceAll(/\s+\b(?:wrap|showLineNumbers)\b/g, '').trimEnd();
        buffer = [`${fencePrefix}${open[2]}${info}`];
        continue;
      }
      out.push(line);
    }
  }

  if (inFence && buffer.length > 0) {
    const token = `@@BMAD_CODEBLOCK_${store.length}@@`;
    store.push(buffer.join('\n'));
    out.push(token);
  }

  return out.join('\n');
}

function protectInlineCode(input, store) {
  let out = '';
  let i = 0;

  while (i < input.length) {
    if (input[i] !== '`') {
      out += input[i];
      i++;
      continue;
    }

    let tickEnd = i;
    while (tickEnd < input.length && input[tickEnd] === '`') tickEnd++;
    const tickCount = tickEnd - i;

    // Find matching closing run of exact length `tickCount` on the same line
    let j = tickEnd;
    let closeStart = -1;
    while (j < input.length && input[j] !== '\n') {
      if (input[j] === '`') {
        let runEnd = j;
        while (runEnd < input.length && input[runEnd] === '`') runEnd++;
        if (runEnd - j === tickCount) {
          closeStart = j;
          break;
        }
        j = runEnd;
      } else {
        j++;
      }
    }

    if (closeStart === -1) {
      out += input.slice(i, tickEnd);
      i = tickEnd;
    } else {
      const span = input.slice(i, closeStart + tickCount);
      const token = `@@BMAD_INLINECODE_${store.length}@@`;
      store.push(span);
      out += token;
      i = closeStart + tickCount;
    }
  }

  return out;
}

function flattenStarlightComponents(input, context) {
  let text = input;

  // <Diagram name="build-run" />
  text = text.replaceAll(/<Diagram\b([^>]*)\/>/gi, (_match, attrs) => {
    const name = readHtmlAttr(attrs, 'name');
    if (!name) return '';
    const sidecar = resolveImageSidecar(`/diagrams/${name}.svg`, context);
    if (sidecar) return formatSidecarBlock(sidecar.text);
    const label = readHtmlAttr(attrs, 'label');
    return label ? `[Diagram: ${label}]` : `[Diagram: ${name}]`;
  });

  // <Aside type="tip" title="Title">...</Aside>
  text = text.replaceAll(/<Aside\b([^>]*)>([\s\S]*?)<\/Aside>/gi, (_match, attrs, inner) => {
    const type = (readHtmlAttr(attrs, 'type') || 'note').toUpperCase();
    const title = readHtmlAttr(attrs, 'title') || '';
    return `\n${formatCalloutLines(type, title, inner.trim().split('\n')).join('\n')}\n`;
  });

  // <Tabs ...>...</Tabs> and <TabItem label="...">...</TabItem>
  text = text.replaceAll(/<\/?Tabs\b[^>]*>/gi, '');
  text = text.replaceAll(/<TabItem\b([^>]*)>([\s\S]*?)<\/TabItem>/gi, (_match, attrs, inner) => {
    const label = readHtmlAttr(attrs, 'label') || 'Option';
    return `\n#### ${label}\n\n${inner.trim()}\n`;
  });

  // <details><summary>Title</summary>...</details>
  text = text.replaceAll(/<details\b[^>]*>([\s\S]*?)<\/details>/gi, (_match, inner) => {
    let heading = '';
    const rest = inner.replace(/<summary\b[^>]*>([\s\S]*?)<\/summary>/i, (_sMatch, summaryText) => {
      heading = summaryText.replaceAll(/<[^>]+>/g, '').trim();
      return '';
    });
    const cleanedBody = rest.trim();
    if (heading) {
      return `\n#### ${heading}\n\n${cleanedBody}\n`;
    }
    return `\n${cleanedBody}\n`;
  });

  // <LinkCard title="..." href="..." description="..." />
  text = text.replaceAll(/<LinkCard\b([^>]*)\/?>/gi, (_match, attrs) => {
    const title = readHtmlAttr(attrs, 'title') || '';
    const href = readHtmlAttr(attrs, 'href') || '';
    const desc = readHtmlAttr(attrs, 'description') || '';
    const link = href ? `[${title || href}](${href})` : title;
    return desc ? `- ${link}: ${desc}` : `- ${link}`;
  });

  // <Card title="...">...</Card>
  text = text.replaceAll(/<Card\b([^>]*)>([\s\S]*?)<\/Card>/gi, (_match, attrs, inner) => {
    const title = readHtmlAttr(attrs, 'title') || '';
    return title ? `\n#### ${title}\n\n${inner.trim()}\n` : `\n${inner.trim()}\n`;
  });

  // <Badge text="..." />
  text = text.replaceAll(/<Badge\b([^>]*)\/?>/gi, (_match, attrs) => {
    const badgeText = readHtmlAttr(attrs, 'text') || '';
    return badgeText ? `[${badgeText}]` : '';
  });

  // Wrapper-only Starlight components
  text = text.replaceAll(/<\/?(?:Steps|CardGrid|FileTree)\b[^>]*>/gi, '');

  // <iframe ...></iframe>
  text = text.replaceAll(/<iframe\b([^>]*)>[\s\S]*?<\/iframe>/gi, (_match, attrs) => {
    const title = readHtmlAttr(attrs, 'title') || '';
    const src = readHtmlAttr(attrs, 'src') || '';
    if (title && src) return `[Embedded content: ${title} (${src})]`;
    if (title) return `[Embedded content: ${title}]`;
    return src ? `[Embedded content: ${src}]` : '';
  });

  return text;
}

function readHtmlAttr(attrString, name) {
  const re = new RegExp(String.raw`\b${name}\s*=\s*(?:"([^"]*)"|'([^']*)'|\{['"]([^'"]*)['"]\})`, 'i');
  const match = re.exec(attrString);
  return match ? (match[1] ?? match[2] ?? match[3] ?? '').trim() : '';
}

function replaceImagesWithSidecars(input, context) {
  // Markdown images: ![alt](src "optional title")
  let text = input.replaceAll(/!\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g, (_match, alt, src) => {
    const sidecar = resolveImageSidecar(src, context);
    if (sidecar) {
      return `\n${formatSidecarBlock(sidecar.text)}\n`;
    }
    const cleanAlt = alt.trim();
    return cleanAlt ? `[Image: ${cleanAlt}]` : '';
  });

  // Raw HTML <img src="..." alt="...">
  text = text.replaceAll(/<img\b([^>]*)\/?>/gi, (_match, attrs) => {
    const src = readHtmlAttr(attrs, 'src');
    const alt = readHtmlAttr(attrs, 'alt');
    const sidecar = resolveImageSidecar(src, context);
    if (sidecar) {
      return `\n${formatSidecarBlock(sidecar.text)}\n`;
    }
    return alt ? `[Image: ${alt}]` : '';
  });

  return text;
}

function formatSidecarBlock(sidecarText) {
  return `\`\`\`text\n${sidecarText.trim()}\n\`\`\``;
}

function rewriteInternalMarkdownLinks(input, context) {
  const { docsRoot, sourceFilePath } = context;
  if (!docsRoot || !sourceFilePath) return input;

  return input.replaceAll(/\[([^\]]+)\]\(([^)\s]+)(\s+"[^"]*")?\)/g, (match, label, rawHref, titlePart = '') => {
    const rewritten = resolveInternalLinkHref(rawHref, context);
    return rewritten === rawHref ? match : `[${label}](${rewritten}${titlePart})`;
  });
}

function resolveInternalLinkHref(rawHref, context) {
  const { docsRoot, sourceFilePath, basePath = '/' } = context;
  if (!rawHref || !docsRoot || !sourceFilePath) return rawHref;
  if (isExternalHref(rawHref) || rawHref.startsWith('#') || rawHref.startsWith('?')) {
    return rawHref;
  }

  const { pathname: linkPath, suffix } = splitHref(rawHref);
  if (!linkPath) return rawHref;

  // Explicit .md / .mdx doc link
  if (/\.(?:md|mdx)$/i.test(linkPath)) {
    const targetPath = resolveAgainstDocsRoot(linkPath, docsRoot, sourceFilePath);
    const rel = path.relative(docsRoot, targetPath).split(path.sep).join('/');
    if (rel.startsWith('..')) return rawHref;
    return `${getMarkdownTwinHref(rel, basePath)}${suffix}`;
  }

  // Skip links to non-doc file extensions (e.g. .png, .pdf, .json, .txt)
  const lastSeg = linkPath.split('/').findLast(Boolean) || '';
  if (lastSeg.includes('.')) return rawHref;

  // Internal route link (e.g. './start/the-bmad-agent/', '/start/install-bmad/', or '/BMAD-METHOD/start/install-bmad/')
  const normalizedBase = normalizeBasePath(basePath);
  let routePath = linkPath;
  if (normalizedBase !== '/' && routePath.startsWith(normalizedBase)) {
    routePath = `/${routePath.slice(normalizedBase.length)}`;
  }

  const targetBase = resolveAgainstDocsRoot(routePath, docsRoot, sourceFilePath);
  const rel = path
    .relative(docsRoot, targetBase)
    .split(path.sep)
    .join('/')
    .replaceAll(/^\/+|\/+$/g, '');
  if (rel.startsWith('..')) return rawHref;

  const candidates = rel === '' ? ['index.md', 'index.mdx'] : [`${rel}.md`, `${rel}.mdx`, `${rel}/index.md`, `${rel}/index.mdx`];
  if (candidates.some((candidate) => existsSync(path.join(docsRoot, candidate)))) {
    return `${getMarkdownTwinHref(rel, basePath)}${suffix}`;
  }

  return rawHref;
}

function resolveAgainstDocsRoot(linkPath, docsRoot, sourceFilePath) {
  if (linkPath.startsWith('/docs/')) {
    return path.join(docsRoot, linkPath.slice(5));
  }
  if (linkPath.startsWith('/')) {
    return path.join(docsRoot, linkPath);
  }
  return path.resolve(path.dirname(sourceFilePath), linkPath);
}

function stripResidualHtml(input) {
  let text = input;

  // Convert <a href="...">text</a> into markdown links
  text = text.replaceAll(/<a\b([^>]*)>([\s\S]*?)<\/a>/gi, (_match, attrs, inner) => {
    const href = readHtmlAttr(attrs, 'href');
    const cleanInner = inner.replaceAll(/<[^>]+>/g, '').trim();
    if (!href) return cleanInner;
    return `[${cleanInner || href}](${href})`;
  });

  // Convert <br> to a space inside Markdown table rows so cells never split, and newline elsewhere
  text = text
    .split('\n')
    .map((line) => (/^[ \t]*\|/.test(line) ? line.replaceAll(/<br\s*\/?>/gi, ' ') : line.replaceAll(/<br\s*\/?>/gi, '\n')))
    .join('\n');

  // Strip known HTML tags and PascalCase JSX tags while preserving inner text
  text = text.replaceAll(/<\/?([A-Za-z][A-Za-z0-9-]*)(\s[^>]*)?\/?>/g, (match, tagName) => {
    if (KNOWN_HTML_TAGS.has(tagName.toLowerCase()) || /^[A-Z]/.test(tagName)) {
      return '';
    }
    return match;
  });

  return text;
}

function restoreTokens(input, store, kind) {
  if (kind === 'CODEBLOCK') {
    return input
      .replaceAll(/^((?:>[ \t]*)+)@@BMAD_CODEBLOCK_(\d+)@@$/gm, (_match, prefix, idx) => {
        const block = store[Number(idx)] ?? '';
        return block
          .split('\n')
          .map((line) => (line.trim() === '' ? prefix.trimEnd() : `${prefix}${line}`))
          .join('\n');
      })
      .replaceAll(/@@BMAD_CODEBLOCK_(\d+)@@/g, (_match, idx) => store[Number(idx)] ?? '');
  }
  return input.replace(new RegExp(String.raw`@@BMAD_${kind}_(\d+)@@`, 'g'), (_match, idx) => store[Number(idx)] ?? '');
}

function collectSidebarPages(items, pageById, placed, target) {
  for (const item of items) {
    if (typeof item === 'string') {
      addPageBySlug(item, pageById, placed, target);
      continue;
    }
    if (item.slug !== undefined) {
      addPageBySlug(item.slug, pageById, placed, target);
      continue;
    }
    if (item.autogenerate?.directory) {
      const dirPrefix = `${item.autogenerate.directory.replaceAll(/^\/+|\/+$/g, '')}/`;
      const matching = pageById
        .values()
        .filter((page) => page.entryId.startsWith(dirPrefix) && !placed.has(page.entryId))
        .toArray()
        .sort((a, b) => a.entryId.localeCompare(b.entryId));
      for (const page of matching) {
        placed.add(page.entryId);
        target.push(page);
      }
      continue;
    }
    if (Array.isArray(item.items)) {
      collectSidebarPages(item.items, pageById, placed, target);
    }
  }
}

function addPageBySlug(slug, pageById, placed, target) {
  const normalized = slug === 'index' ? '' : slug.replaceAll(/^\/+|\/+$/g, '');
  const page = pageById.get(normalized);
  if (page && !placed.has(page.entryId)) {
    placed.add(page.entryId);
    target.push(page);
  }
}

export { SECTION_LABELS } from '../sidebar.mjs';
