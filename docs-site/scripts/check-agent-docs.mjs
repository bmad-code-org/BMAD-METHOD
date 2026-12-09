/**
 * Agent & Accessibility Docs Verification Script
 *
 * Verifies the Dual HTML + Lossless Plain-Text pipeline end to end:
 *   1. Every hand-authored diagram in `src/diagrams/*.svg` has a non-empty `<name>.txt` sidecar.
 *   2. Any raster/image `.txt` sidecars in `docs/images/` or `public/img/` are non-empty.
 *   3. Every built HTML doc route in `dist/` (excluding `404.html` and redirect stubs):
 *      - has a matching non-empty `.md` twin (`dist/index.md` or `dist/<route>.md`)
 *      - contains zero raw `<svg` tags, zero unresolved `/diagrams/*.svg` image refs,
 *        and zero Starlight directive/component chrome (`:::note`, `<Tabs`, `<details`, etc.)
 *      - exposes `<link rel="alternate" type="text/markdown" href="...">` in its HTML `<head>`
 *      - links every inlined `.bmad-diagram` SVG via `aria-describedby` to a non-empty
 *        `.sr-only` description element in the same HTML page
 *   4. `dist/docs-index.txt` exists, is non-empty, contains zero `<svg` tags, and lists every
 *      built doc route's `.md` URL.
 *
 * Usage:
 *   node docs-site/scripts/check-agent-docs.mjs
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  getMarkdownTwinHref,
  getMarkdownTwinRelativePath,
  isDocPageId,
  normalizeBasePath,
  parseFrontmatter,
  stripMarkdownCode,
} from '../src/lib/agent-docs.mjs';
import { getSiteUrl } from '../src/lib/site-url.mjs';
import { isExternalHref, splitHref } from '../src/lib/url-parts.mjs';

const RAW_SVG_RE = /<svg\b/i;
const UNRESOLVED_DIAGRAM_IMG_RE = /!\[[^\]]*\]\([^)]*\/diagrams\/[^)]+\.svg\)/i;
const STARLIGHT_LEAK_RE =
  /(?:^:::(?:note|tip|caution|danger)\b|<\/?(?:Tabs|TabItem|Aside|details|summary)\b|starlight-aside|data-pagefind)/im;

/**
 * Run all Dual HTML + Plain-Text verification checks and throw if any problem is found.
 *
 * @param {object} [options]
 * @param {string} [options.siteRoot] - Path to `docs-site/`.
 * @param {string} [options.distDir] - Path to built `dist/` directory.
 * @param {string} [options.basePath] - Site base path (e.g. '/' or '/BMAD-METHOD/').
 * @returns {{ svgCount: number, rasterSidecarCount: number, routeCount: number, indexEntryCount: number }}
 */
export function verifyAgentDocs(options = {}) {
  const siteRoot = options.siteRoot || path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const distDir = options.distDir || path.join(siteRoot, 'dist');
  const basePath = normalizeBasePath(options.basePath || new URL(getSiteUrl()).pathname);

  const problems = [];
  const svgCount = checkSvgSidecars(siteRoot, problems);
  const rasterSidecarCount = checkExtraSidecars(siteRoot, problems);
  checkExportedSidecarParity(siteRoot, problems);
  checkProTipsFrontmatter(siteRoot, problems);

  if (!fs.existsSync(distDir)) {
    problems.push(`Build output directory not found: ${distDir} (run "npm run build" first)`);
    throw new Error(formatError(problems));
  }

  const routes = collectBuiltDocRoutes(distDir);
  if (routes.length === 0) {
    problems.push(`No built HTML documentation routes found in ${distDir}`);
  }

  for (const { entryId, htmlPath, html } of routes) {
    checkRouteArtifacts({ entryId, htmlPath, html, distDir, basePath, problems });
  }

  const indexEntryCount = checkDocsIndex({ distDir, routes, basePath, problems });

  if (problems.length > 0) {
    throw new Error(formatError(problems));
  }

  return {
    svgCount,
    rasterSidecarCount,
    routeCount: routes.length,
    indexEntryCount,
  };
}

function checkSvgSidecars(siteRoot, problems) {
  const diagramsDir = path.join(siteRoot, 'src', 'diagrams');
  if (!fs.existsSync(diagramsDir)) {
    problems.push(`Diagrams directory not found: ${diagramsDir}`);
    return 0;
  }

  const svgs = fs
    .readdirSync(diagramsDir)
    .filter((name) => name.endsWith('.svg'))
    .sort();

  for (const svgName of svgs) {
    const txtName = svgName.replace(/\.svg$/i, '.txt');
    const txtPath = path.join(diagramsDir, txtName);
    if (!fs.existsSync(txtPath)) {
      problems.push(`Missing diagram sidecar: src/diagrams/${txtName} (for ${svgName})`);
      continue;
    }
    const content = fs.readFileSync(txtPath, 'utf8').trim();
    if (content.length === 0) {
      problems.push(`Empty diagram sidecar: src/diagrams/${txtName}`);
    }
    if (RAW_SVG_RE.test(content)) {
      problems.push(`Raw <svg> found inside diagram sidecar: src/diagrams/${txtName}`);
    }
  }

  return svgs.length;
}

function checkExtraSidecars(siteRoot, problems) {
  const extraDirs = [path.join(siteRoot, 'public', 'img'), path.resolve(siteRoot, '..', 'docs', 'images')];
  let count = 0;

  for (const dir of extraDirs) {
    if (!fs.existsSync(dir)) continue;
    const txts = fs
      .readdirSync(dir)
      .filter((name) => name.endsWith('.txt'))
      .sort();

    for (const txtName of txts) {
      count++;
      const txtPath = path.join(dir, txtName);
      const content = fs.readFileSync(txtPath, 'utf8').trim();
      if (content.length === 0) {
        problems.push(`Empty image sidecar: ${path.relative(path.resolve(siteRoot, '..'), txtPath)}`);
      }
      if (RAW_SVG_RE.test(content)) {
        problems.push(`Raw <svg> found inside image sidecar: ${path.relative(path.resolve(siteRoot, '..'), txtPath)}`);
      }
    }
  }

  return count;
}

function checkExportedSidecarParity(siteRoot, problems) {
  const srcSidecar = path.join(siteRoot, 'src', 'diagrams', 'bmad-delivery-loop.txt');
  const exportedSidecar = path.resolve(siteRoot, '..', 'docs', 'images', 'bmad-delivery-loop.txt');
  if (!fs.existsSync(srcSidecar) || !fs.existsSync(exportedSidecar)) return;

  const srcText = fs.readFileSync(srcSidecar, 'utf8').replaceAll(/\r\n?/g, '\n').trim();
  const exportedText = fs.readFileSync(exportedSidecar, 'utf8').replaceAll(/\r\n?/g, '\n').trim();
  if (srcText !== exportedText) {
    problems.push(
      'Exported sidecar drift: docs/images/bmad-delivery-loop.txt differs from docs-site/src/diagrams/bmad-delivery-loop.txt (run "npm run export-readme-diagrams")',
    );
  }
}

function checkProTipsFrontmatter(siteRoot, problems) {
  const tipsDir = path.resolve(siteRoot, '..', 'docs', 'tips');
  if (!fs.existsSync(tipsDir)) return;

  for (const name of fs.readdirSync(tipsDir).sort()) {
    if (!name.endsWith('.md') || name === 'index.md') continue;
    const tipPath = path.join(tipsDir, name);
    const { data } = parseFrontmatter(fs.readFileSync(tipPath, 'utf8'));
    if (data.draft) continue;

    const rel = `docs/tips/${name}`;
    if (!Array.isArray(data.tags) || data.tags.length === 0) {
      problems.push(`Pro Tip missing non-empty "tags" frontmatter: ${rel}`);
    }
    if (!data.contributor || String(data.contributor).trim().length === 0) {
      problems.push(`Pro Tip missing "contributor" frontmatter: ${rel}`);
    }
    if (!data.validated || String(data.validated).trim().length === 0) {
      problems.push(`Pro Tip missing "validated" frontmatter: ${rel}`);
    }
  }
}

function checkMarkdownTwinLinks(mdWithoutCode, mdRelPath, distDir, basePath, problems) {
  const linkRe = /(?<!!)\[[^\]]+\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g;
  for (const match of mdWithoutCode.matchAll(linkRe)) {
    const rawHref = match[1];
    if (isExternalHref(rawHref) || rawHref.startsWith('#') || rawHref.startsWith('?')) continue;

    const { pathname: linkPath } = splitHref(rawHref);
    if (!linkPath || !linkPath.endsWith('.md')) continue;

    if (!linkPath.startsWith(basePath)) {
      problems.push(`Unrewritten internal .md link "${rawHref}" in .md twin: dist/${mdRelPath}`);
      continue;
    }

    const relTarget = linkPath.slice(basePath.length);
    const targetFile = path.join(distDir, relTarget);
    if (!fs.existsSync(targetFile)) {
      problems.push(`Broken internal .md link "${rawHref}" in .md twin: dist/${mdRelPath} (missing dist/${relTarget})`);
    }
  }
}

function collectBuiltDocRoutes(distDir) {
  const routes = [];
  walkHtmlIndexFiles(distDir, distDir, routes);
  return routes.sort((a, b) => a.entryId.localeCompare(b.entryId));
}

function walkHtmlIndexFiles(rootDir, currentDir, routes) {
  for (const entry of fs.readdirSync(currentDir, { withFileTypes: true })) {
    const fullPath = path.join(currentDir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === '_astro' || entry.name === 'pagefind') continue;
      walkHtmlIndexFiles(rootDir, fullPath, routes);
      continue;
    }

    if (entry.name !== 'index.html') continue;

    const html = fs.readFileSync(fullPath, 'utf8');
    if (html.includes('http-equiv="refresh"')) continue;

    const relDir = path.relative(rootDir, currentDir).split(path.sep).join('/');
    const entryId = relDir === '' || relDir === '.' ? '' : relDir;
    if (!isDocPageId(entryId)) continue;

    routes.push({ entryId, htmlPath: fullPath, html });
  }
}

function checkRouteArtifacts({ entryId, htmlPath, html, distDir, basePath, problems }) {
  const routeLabel = entryId || '/';
  const mdRelPath = getMarkdownTwinRelativePath(entryId);
  const mdPath = path.join(distDir, mdRelPath);
  const mdHref = getMarkdownTwinHref(entryId, basePath);

  if (fs.existsSync(mdPath)) {
    const md = fs.readFileSync(mdPath, 'utf8');
    if (md.trim().length === 0) {
      problems.push(`Empty .md twin: dist/${mdRelPath}`);
    }
    const mdWithoutCode = stripMarkdownCode(md);
    if (RAW_SVG_RE.test(mdWithoutCode)) {
      problems.push(`Raw <svg> tag found in .md twin: dist/${mdRelPath}`);
    }
    if (UNRESOLVED_DIAGRAM_IMG_RE.test(mdWithoutCode)) {
      problems.push(`Unresolved /diagrams/*.svg reference in .md twin: dist/${mdRelPath}`);
    }
    if (STARLIGHT_LEAK_RE.test(mdWithoutCode)) {
      problems.push(`Raw Starlight/HTML directive leak found in .md twin: dist/${mdRelPath}`);
    }
    checkMarkdownTwinLinks(mdWithoutCode, mdRelPath, distDir, basePath, problems);
  } else {
    problems.push(`Missing .md twin for route ${routeLabel}: expected dist/${mdRelPath}`);
  }

  const alternateRe = new RegExp(`<link[^>]*rel="alternate"[^>]*type="text/markdown"[^>]*href="${escapeRegExp(mdHref)}"[^>]*>`, 'i');
  if (!alternateRe.test(html)) {
    problems.push(`Missing <link rel="alternate" type="text/markdown" href="${mdHref}"> in ${path.relative(distDir, htmlPath)}`);
  }

  checkHtmlDiagramAccessibility(html, path.relative(distDir, htmlPath), problems);
}

function checkHtmlDiagramAccessibility(html, relHtmlPath, problems) {
  const svgTagRe = /<svg\b[^>]*class="[^"]*\bbmad-diagram\b[^"]*"[^>]*>/gi;
  for (const match of html.matchAll(svgTagRe)) {
    const openTag = match[0];
    const descMatch = /\baria-describedby="([^"]+)"/i.exec(openTag);
    if (!descMatch) {
      problems.push(`Inlined .bmad-diagram SVG missing aria-describedby in ${relHtmlPath}`);
      continue;
    }

    const descIds = descMatch[1].split(/\s+/).filter((id) => id.startsWith('diagram-desc-'));
    if (descIds.length === 0) {
      problems.push(`Inlined .bmad-diagram SVG aria-describedby does not reference diagram-desc-* in ${relHtmlPath}`);
      continue;
    }

    for (const descId of descIds) {
      const divRe = new RegExp(
        String.raw`<(?:div|span)[^>]*class="[^"]*\bsr-only\b[^"]*"[^>]*id="${escapeRegExp(descId)}"[^>]*>([\s\S]*?)</(?:div|span)>`,
        'i',
      );
      const idFirstRe = new RegExp(
        String.raw`<(?:div|span)[^>]*id="${escapeRegExp(descId)}"[^>]*class="[^"]*\bsr-only\b[^"]*"[^>]*>([\s\S]*?)</(?:div|span)>`,
        'i',
      );
      const elMatch = divRe.exec(html) || idFirstRe.exec(html);
      if (!elMatch) {
        problems.push(`Missing .sr-only description element #${descId} in ${relHtmlPath}`);
      } else if (elMatch[1].replaceAll(/<[^>]+>/g, '').trim().length === 0) {
        problems.push(`Empty .sr-only description element #${descId} in ${relHtmlPath}`);
      }
    }
  }
}

function checkDocsIndex({ distDir, routes, basePath, problems }) {
  const indexPath = path.join(distDir, 'docs-index.txt');
  if (!fs.existsSync(indexPath)) {
    problems.push('Missing plain-text index: dist/docs-index.txt');
    return 0;
  }

  const content = fs.readFileSync(indexPath, 'utf8');
  if (content.trim().length === 0) {
    problems.push('Empty plain-text index: dist/docs-index.txt');
    return 0;
  }
  if (RAW_SVG_RE.test(content)) {
    problems.push('Raw <svg> tag found in dist/docs-index.txt');
  }

  let listed = 0;
  for (const { entryId } of routes) {
    const mdHref = getMarkdownTwinHref(entryId, basePath);
    if (content.includes(`(${mdHref})`)) {
      listed++;
    } else {
      problems.push(`Route missing from dist/docs-index.txt: ${mdHref}`);
    }
  }
  return listed;
}

function escapeRegExp(str) {
  return str.replaceAll(/[.*+?^${}()|[\]\\]/g, String.raw`\$&`);
}

function formatError(problems) {
  return `Agent docs verification failed (${problems.length} issue${problems.length === 1 ? '' : 's'}):\n  - ${problems.join('\n  - ')}`;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const result = verifyAgentDocs();
    console.log(
      `Agent docs checks passed: ${result.svgCount} SVG sidecars, ${result.rasterSidecarCount} image sidecars, ${result.routeCount} .md twins, ${result.indexEntryCount} docs-index.txt entries.`,
    );
  } catch (error) {
    console.error(error.message);
    process.exit(1);
  }
}
