/**
 * Astro integration that emits a clean, lossless, token-efficient plain-text
 * Markdown twin (`*.md`) for every built documentation page, plus a site-wide
 * plain-text index (`dist/docs-index.txt`).
 *
 * Output layout:
 *   dist/index.html                      -> dist/index.md
 *   dist/tips/index.html                 -> dist/tips.md (with flattened catalog of all tips)
 *   dist/start/how-bmad-works/index.html -> dist/start/how-bmad-works.md
 *   dist/docs-index.txt                  -> plain-text catalog of every .md twin
 *
 * Every diagram image reference is replaced inline with its lossless `.txt`
 * sidecar, Starlight asides / tabs / `<details>` are flattened cleanly, and
 * raw HTML / `<svg>` bloat is stripped completely.
 */

import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  buildDocsIndex,
  buildTipsCatalogMarkdown,
  convertDocToAgentMarkdown,
  getMarkdownTwinHref,
  getMarkdownTwinRelativePath,
  isDocPageId,
  normalizeBasePath,
} from '../lib/agent-docs.mjs';

/**
 * Create the BMad agent plain-text documentation integration.
 *
 * @param {object} [options]
 * @param {Array<object>} [options.sidebar=[]] - Starlight sidebar config for ordering `docs-index.txt`.
 * @returns {import('astro').AstroIntegration}
 */
export default function bmadAgentText(options = {}) {
  const { sidebar = [] } = options;
  let siteRoot = '';
  let basePath = '/';
  let siteUrl = '';
  let siteOrigin = '';

  return {
    name: 'bmad-agent-text',
    hooks: {
      'astro:config:done'({ config }) {
        siteRoot = fileURLToPath(config.root);
        basePath = normalizeBasePath(config.base || '/');
        if (config.site) {
          const parsed = new URL(config.site);
          siteOrigin = parsed.origin;
          siteUrl = config.site.replace(/\/$/, '');
        }
      },

      'astro:build:done'({ dir, logger }) {
        const distDir = fileURLToPath(dir);
        const docsRoot = path.join(siteRoot, 'src', 'content', 'docs');
        const builtRoutes = collectBuiltDocRoutes(distDir);

        const convertedPages = [];
        for (const entryId of builtRoutes) {
          const sourceFilePath = findDocSourceFile(docsRoot, entryId);
          if (!sourceFilePath) {
            logger.warn(`bmad-agent-text: no source markdown found for route "${entryId || '/'}"`);
            continue;
          }

          const raw = readFileSync(sourceFilePath, 'utf8');
          const converted = convertDocToAgentMarkdown(raw, {
            siteRoot,
            docsRoot,
            sourceFilePath,
            entryId,
            basePath,
            siteOrigin,
          });

          convertedPages.push({
            entryId,
            mdRelPath: getMarkdownTwinRelativePath(entryId),
            mdHref: getMarkdownTwinHref(entryId, basePath),
            ...converted,
          });
        }

        const orderedTips = orderTipsBySidebar(
          convertedPages.filter((page) => page.entryId.startsWith('tips/')),
          sidebar,
        );
        const tipsCatalogMd = buildTipsCatalogMarkdown(orderedTips);

        for (const page of convertedPages) {
          let markdown = page.markdown;
          if (page.entryId === 'tips' && tipsCatalogMd) {
            markdown = injectCatalogAfterSourceLine(markdown, tipsCatalogMd);
          }

          const mdOutPath = path.join(distDir, page.mdRelPath);
          mkdirSync(path.dirname(mdOutPath), { recursive: true });
          writeFileSync(mdOutPath, markdown, 'utf8');
        }

        const indexContent = buildDocsIndex(convertedPages, { sidebar, siteUrl });
        writeFileSync(path.join(distDir, 'docs-index.txt'), indexContent, 'utf8');

        logger.info(`generated ${convertedPages.length} plain-text .md twins and docs-index.txt`);
      },
    },
  };
}

/**
 * Walk `dist/` for built HTML doc pages, skipping redirect stubs and non-doc routes.
 *
 * @param {string} distDir
 * @returns {string[]} Normalized entry IDs ('' for root index, 'start/how-bmad-works', etc.).
 */
function collectBuiltDocRoutes(distDir) {
  const routes = [];
  walkHtmlIndexFiles(distDir, distDir, routes);
  return routes.sort();
}

function walkHtmlIndexFiles(rootDir, currentDir, routes) {
  for (const entry of readdirSync(currentDir, { withFileTypes: true })) {
    const fullPath = path.join(currentDir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === '_astro' || entry.name === 'pagefind') continue;
      walkHtmlIndexFiles(rootDir, fullPath, routes);
      continue;
    }

    if (entry.name !== 'index.html') continue;

    const html = readFileSync(fullPath, 'utf8');
    if (html.includes('http-equiv="refresh"')) continue;

    const relDir = path.relative(rootDir, currentDir).split(path.sep).join('/');
    const entryId = relDir === '' || relDir === '.' ? '' : relDir;
    if (!isDocPageId(entryId)) continue;

    routes.push(entryId);
  }
}

function findDocSourceFile(docsRoot, entryId) {
  const candidates =
    entryId === '' ? ['index.md', 'index.mdx'] : [`${entryId}.md`, `${entryId}.mdx`, `${entryId}/index.md`, `${entryId}/index.mdx`];

  for (const rel of candidates) {
    const full = path.join(docsRoot, rel);
    if (existsSync(full)) return full;
  }
  return undefined;
}

function orderTipsBySidebar(tips, sidebar) {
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
    const ai = order.has(a.entryId) ? order.get(a.entryId) : Number.MAX_SAFE_INTEGER;
    const bi = order.has(b.entryId) ? order.get(b.entryId) : Number.MAX_SAFE_INTEGER;
    return ai !== bi ? ai - bi : a.entryId.localeCompare(b.entryId);
  });
}

function injectCatalogAfterSourceLine(markdown, catalogMd) {
  const match = /^Source: [^\n]+$/m.exec(markdown);
  if (!match) {
    return `${markdown.trimEnd()}\n\n${catalogMd}\n`;
  }
  const insertAt = match.index + match[0].length;
  return `${markdown.slice(0, insertAt)}\n\n${catalogMd}${markdown.slice(insertAt)}`.replace(/\n{3,}/g, '\n\n');
}
