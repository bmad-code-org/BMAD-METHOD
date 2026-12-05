/**
 * Documentation Link Validator
 *
 * Validates site-relative and relative links in markdown files using a GFM/CommonMark
 * AST (`unified` + `remark-parse` + `remark-gfm`) and `github-slugger` for exact
 * GitHub heading anchor matching.
 *
 * What it checks:
 * - All internal markdown links point to existing doc files
 * - Anchor links (#section) point to valid headings (ignoring headings inside code blocks)
 *
 * What it fixes (--write):
 * - Broken links where the target file can be found elsewhere in /docs
 *
 * Usage:
 *   node docs-site/scripts/validate-doc-links.js           # Dry run (validate and show issues)
 *   node docs-site/scripts/validate-doc-links.js --write   # Fix auto-fixable issues
 */

const fs = require('node:fs');
const path = require('node:path');
const { unified } = require('unified');
const remarkParse = require('remark-parse').default;
const remarkGfm = require('remark-gfm').default;
const { toString } = require('mdast-util-to-string');
const { visit } = require('unist-util-visit');
const GithubSlugger = require('github-slugger').default;
const { isExternalHref, splitHref } = require('../src/lib/url-parts.mjs');

const DOCS_ROOT = path.resolve(__dirname, '../../docs');
const DRY_RUN = !process.argv.includes('--write');

// Frontmatter delimiter at the start of a markdown file (with optional UTF-8 BOM)
const FRONTMATTER_RE = /^\uFEFF?---[ \t]*\r?\n[\s\S]*?\r?\n---[ \t]*(?:\r?\n|$)/;

// File extensions that are static assets, not markdown docs
const STATIC_ASSET_EXTENSIONS = new Set(['.zip', '.txt', '.pdf', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.ico']);

// Custom Astro page routes (not part of the docs content collection)
const CUSTOM_PAGE_ROUTES = new Set([]);

const markdownParser = unified().use(remarkParse).use(remarkGfm);

// ── Main ─────────────────────────────────────────────────────────────────

function main() {
  console.log(`\nValidating docs in: ${DOCS_ROOT}`);
  console.log(`Mode: ${DRY_RUN ? 'DRY RUN (use --write to fix)' : 'WRITE MODE'}\n`);

  const files = getMarkdownFiles(DOCS_ROOT);
  console.log(`Found ${files.length} markdown files\n`);

  const anchorCache = new Map();
  let totalIssues = 0;
  let autoFixable = 0;
  let needsReview = 0;
  let manualCheck = 0;
  let filesWithIssues = 0;

  for (const filePath of files) {
    const relativePath = path.relative(DOCS_ROOT, filePath);
    const { content, issues } = processFile(filePath, { docsRoot: DOCS_ROOT, allFiles: files, anchorCache });

    if (issues.length > 0) {
      filesWithIssues++;
      totalIssues += issues.length;

      console.log(`\n${relativePath}`);

      for (const issue of issues) {
        if (issue.status === 'auto-fixable') {
          autoFixable++;
          console.log(`  [FIX] ${issue.href}`);
          console.log(`     -> ${issue.suggestedFix}`);
        } else if (issue.status === 'needs-review') {
          needsReview++;
          console.log(`  [REVIEW] ${issue.href}`);
          console.log(`     Multiple matches found:`);
          for (const candidate of issue.candidates) {
            console.log(`       - ${candidate}`);
          }
        } else if (issue.type === 'broken-anchor') {
          manualCheck++;
          console.log(`  [MANUAL] ${issue.href}`);
          console.log(`     ${issue.message}`);
        } else {
          manualCheck++;
          console.log(`  [MANUAL] ${issue.href}`);
          console.log(`     File not found anywhere - may need to remove link`);
        }
      }

      if (!DRY_RUN) {
        const fixableIssues = issues.filter((i) => i.status === 'auto-fixable');
        if (fixableIssues.length > 0) {
          const updated = applyFixes(content, fixableIssues);
          fs.writeFileSync(filePath, updated, 'utf-8');
        }
      }
    }
  }

  console.log(`\n${'─'.repeat(60)}`);
  console.log(`\nSummary:`);
  console.log(`   Files scanned: ${files.length}`);
  console.log(`   Files with issues: ${filesWithIssues}`);
  console.log(`   Total issues: ${totalIssues}`);

  if (totalIssues > 0) {
    console.log(`\n   Breakdown:`);
    console.log(`     Auto-fixable:  ${autoFixable}`);
    console.log(`     Needs review:  ${needsReview}`);
    console.log(`     Manual check:  ${manualCheck}`);
  }

  if (totalIssues === 0) {
    console.log(`\n   All links valid!`);
  } else if (DRY_RUN && autoFixable > 0) {
    console.log(`\nRun with --write to auto-fix ${autoFixable} issue(s)`);
  }

  console.log('');
  process.exit(totalIssues > 0 ? 1 : 0);
}

// ── File processing ──────────────────────────────────────────────────────

/**
 * Process a single markdown file and return any broken link or anchor issues.
 *
 * @param {string} filePath - Absolute path to the markdown file.
 * @param {{ docsRoot?: string, allFiles?: string[], anchorCache?: Map<string, Set<string>> }} [options]
 * @returns {{ content: string, issues: object[] }}
 */
function processFile(filePath, options = {}) {
  const docsRoot = path.resolve(options.docsRoot || DOCS_ROOT);
  const allFiles = options.allFiles || getMarkdownFiles(docsRoot);
  const anchorCache = options.anchorCache || new Map();

  const content = fs.readFileSync(filePath, 'utf-8');
  const { body, offset } = stripFrontmatter(content);
  const tree = markdownParser.parse(body);
  const issues = [];

  const { linkRefIds, imageRefIds } = collectReferenceUsage(tree);

  visit(tree, ['link', 'definition'], (node) => {
    // Skip GFM footnote definitions (`[^1]: note`) and definitions referenced exclusively by images
    if (node.type === 'definition') {
      if (node.label?.startsWith('^')) return;
      if (imageRefIds.has(node.identifier) && !linkRefIds.has(node.identifier)) return;
    }

    const href = node.url;
    if (!href || isExternalHref(href)) return;

    const { pathname: linkPath, search, hash } = splitHref(href);
    const anchor = hash ? hash.slice(1) : null;

    // Skip static asset links (checking pathname after stripping ?query and #hash)
    const ext = path.extname(linkPath).toLowerCase();
    if (STATIC_ASSET_EXTENSIONS.has(ext)) {
      return;
    }

    // Skip custom Astro page routes
    if (CUSTOM_PAGE_ROUTES.has(linkPath)) {
      return;
    }

    const linkText = node.type === 'link' ? toString(node) : node.label || node.identifier || '';

    // Same-page anchor link (#section) or query-only link (?foo=1)
    if (linkPath === '') {
      if (anchor) {
        const anchors = getAnchorsForFile(filePath, anchorCache, content);
        if (!hasMatchingAnchor(anchors, anchor)) {
          issues.push({
            type: 'broken-anchor',
            linkText,
            href,
            anchor,
            status: 'manual-check',
            message: `Anchor "#${anchor}" not found`,
          });
        }
      }
      return;
    }

    // Validate the link target exists
    const targetFile = resolveLink(linkPath, filePath, docsRoot);

    if (!targetFile) {
      const candidates = findFileWithContext(linkPath, allFiles);
      const range = findDestinationRange(content, node, offset);
      const issue = {
        type: 'broken-link',
        linkText,
        href,
        linkPath,
        urlStart: range?.start ?? null,
        urlEnd: range?.end ?? null,
        angleBracketed: range?.angleBracketed ?? false,
      };

      if (candidates.length === 1 && range !== null) {
        issue.status = 'auto-fixable';
        issue.suggestedFix = fileToSiteRelative(candidates[0], docsRoot) + (search || '') + (hash || '');
        issue.foundAt = path.relative(docsRoot, candidates[0]);
      } else if (candidates.length > 1) {
        issue.status = 'needs-review';
        issue.candidates = candidates.map((c) => path.relative(docsRoot, c));
      } else {
        issue.status = 'manual-check';
      }

      issues.push(issue);
      return;
    }

    // Validate anchor on target file if present
    if (anchor) {
      const anchors = getAnchorsForFile(targetFile, anchorCache);
      if (!hasMatchingAnchor(anchors, anchor)) {
        issues.push({
          type: 'broken-anchor',
          linkText,
          href,
          anchor,
          status: 'manual-check',
          message: `Anchor "#${anchor}" not found`,
        });
      }
    }
  });

  return { content, issues };
}

/**
 * Apply auto-fixable link updates using character-offset splicing and proper
 * Markdown destination escaping so unrelated formatting and code blocks remain untouched.
 *
 * @param {string} content
 * @param {object[]} issues
 * @returns {string}
 */
function applyFixes(content, issues) {
  const edits = issues
    .filter((issue) => issue.status === 'auto-fixable' && issue.suggestedFix && issue.urlStart !== null && issue.urlEnd !== null)
    .sort((a, b) => b.urlStart - a.urlStart);

  let updated = content;
  for (const edit of edits) {
    const serialized = formatMarkdownDestination(edit.suggestedFix, { angleBracketed: Boolean(edit.angleBracketed) });
    updated = updated.slice(0, edit.urlStart) + serialized + updated.slice(edit.urlEnd);
  }
  return updated;
}

// ── Markdown & Anchor helpers ────────────────────────────────────────────

/**
 * Collect identifiers referenced by linkReference vs imageReference nodes in an MDAST tree.
 */
function collectReferenceUsage(tree) {
  const linkRefIds = new Set();
  const imageRefIds = new Set();

  visit(tree, ['linkReference', 'imageReference'], (node) => {
    if (node.type === 'linkReference') {
      linkRefIds.add(node.identifier);
    } else {
      imageRefIds.add(node.identifier);
    }
  });

  return { linkRefIds, imageRefIds };
}

/**
 * Extract GitHub-compatible heading anchor slugs from a markdown file.
 * Uses `remark-parse` + `remark-gfm` so headings inside fenced code blocks are
 * never mistaken for headings, excludes inline HTML tags (`includeHtml: false`)
 * to match Astro/Starlight, and uses `github-slugger` for emoji handling and
 * `-1`/`-2` duplicate heading deduplication.
 *
 * @param {string} content
 * @returns {Set<string>}
 */
function extractAnchors(content) {
  const { body } = stripFrontmatter(content);
  const tree = markdownParser.parse(body);
  const slugger = new GithubSlugger();
  const anchors = new Set();

  visit(tree, 'heading', (node) => {
    anchors.add(slugger.slug(toString(node, { includeHtml: false })));
  });

  return anchors;
}

function getAnchorsForFile(filePath, cache, knownContent) {
  if (!cache.has(filePath)) {
    const text = knownContent ?? fs.readFileSync(filePath, 'utf-8');
    cache.set(filePath, extractAnchors(text));
  }
  return cache.get(filePath);
}

function hasMatchingAnchor(anchors, anchor) {
  if (anchors.has(anchor)) return true;
  try {
    return anchors.has(decodeURIComponent(anchor));
  } catch {
    return false;
  }
}

/**
 * Strip YAML frontmatter (and any leading UTF-8 BOM even without frontmatter)
 * while returning the exact character offset where `body` begins in `content`.
 *
 * @param {string} content
 * @returns {{ body: string, offset: number }}
 */
function stripFrontmatter(content) {
  const match = content.match(FRONTMATTER_RE);
  if (match) return { body: content.slice(match[0].length), offset: match[0].length };
  if (content.startsWith('\uFEFF')) return { body: content.slice(1), offset: 1 };
  return { body: content, offset: 0 };
}

/**
 * Locate the exact character offset span `[start, end)` of the URL destination
 * inside a `link` or `definition` AST node, verifying that the raw source span
 * decodes back to `node.url`.
 *
 * @param {string} content - Full original file contents.
 * @param {object} node - MDAST `link` or `definition` node.
 * @param {number} bodyOffset - Character offset where the markdown body starts.
 * @returns {{ start: number, end: number, angleBracketed: boolean } | null}
 */
function findDestinationRange(content, node, bodyOffset) {
  if (!node.position?.start || !node.position?.end) return null;

  const nodeStart = bodyOffset + node.position.start.offset;
  const nodeEnd = bodyOffset + node.position.end.offset;
  let range = null;

  if (node.type === 'link') {
    if (content[nodeStart] !== '[') return null;

    const labelEnd =
      node.children?.length > 0 && node.children.at(-1).position?.end
        ? bodyOffset + node.children.at(-1).position.end.offset
        : nodeStart + 1;
    const openParen = content.indexOf('](', labelEnd);
    if (openParen === -1 || openParen >= nodeEnd) return null;

    range = scanDestination(content, openParen + 2, nodeEnd - 1, true);
  } else if (node.type === 'definition') {
    let cursor = nodeStart + 1;
    while (cursor < nodeEnd - 1) {
      if (content[cursor] === '\\') {
        cursor += 2;
        continue;
      }
      if (content[cursor] === ']' && content[cursor + 1] === ':') {
        range = scanDestination(content, cursor + 2, nodeEnd, false);
        break;
      }
      cursor++;
    }
  }

  if (!range) return null;

  // Verify the extracted raw span actually parses back to node.url so exotic
  // multiline/container constructs never corrupt surrounding Markdown.
  const raw = content.slice(range.start, range.end);
  if (!verifyDestination(raw, range.angleBracketed, node.url)) {
    return null;
  }

  return range;
}

function scanDestination(content, startCursor, limit, balanceParens) {
  let cursor = skipWhitespaceAndBlockquotePrefixes(content, startCursor, limit);

  if (content[cursor] === '<') {
    const start = cursor + 1;
    cursor = start;
    while (cursor < limit) {
      if (content[cursor] === '\\' && cursor + 1 < limit) {
        cursor += 2;
        continue;
      }
      if (content[cursor] === '>') {
        return { start, end: cursor, angleBracketed: true };
      }
      cursor++;
    }
    return null;
  }

  const start = cursor;
  let depth = 0;
  while (cursor < limit) {
    const ch = content[cursor];
    if (ch === '\\' && cursor + 1 < limit) {
      cursor += 2;
      continue;
    }
    if (/\s/.test(ch)) break;
    if (balanceParens) {
      if (ch === '(') {
        depth++;
      } else if (ch === ')') {
        if (depth === 0) break;
        depth--;
      }
    }
    cursor++;
  }

  return { start, end: cursor, angleBracketed: false };
}

function skipWhitespaceAndBlockquotePrefixes(content, startCursor, limit) {
  let cursor = startCursor;
  while (cursor < limit) {
    const ch = content[cursor];
    if (ch === ' ' || ch === '\t') {
      cursor++;
      continue;
    }
    if (ch === '\r' || ch === '\n') {
      cursor++;
      // After a line break inside a blockquote, skip continuation markers (`> `).
      while (cursor < limit) {
        const lineStart = cursor;
        while (cursor < limit && (content[cursor] === ' ' || content[cursor] === '\t')) cursor++;
        if (cursor < limit && content[cursor] === '>') {
          cursor++;
          if (cursor < limit && (content[cursor] === ' ' || content[cursor] === '\t')) cursor++;
          continue;
        }
        cursor = lineStart;
        break;
      }
      continue;
    }
    break;
  }
  return cursor;
}

function verifyDestination(raw, angleBracketed, expectedUrl) {
  const probe = angleBracketed ? `[x](<${raw}>)` : `[x](${raw})`;
  const parsed = markdownParser.parse(probe);
  const link = parsed.children[0]?.children?.[0];
  return link?.type === 'link' && link.url === expectedUrl;
}

/**
 * Serialize a decoded URL for splicing into a CommonMark link destination
 * (bare or inside `<...>`) so whitespace, unbalanced parentheses, control
 * characters, and literal entities round-trip without breaking Markdown parsing.
 *
 * @param {string} url
 * @param {{ angleBracketed?: boolean }} [options]
 * @returns {string}
 */
function formatMarkdownDestination(url, { angleBracketed = false } = {}) {
  let out = url.replaceAll(/&(?=[a-zA-Z0-9#]+;)/g, '&amp;');
  out = out.replaceAll(/\\(?=[!"#$%&'()*+,\-./:;<=>?@[\\\]^_`{|}~])/g, '&#92;');

  if (angleBracketed) {
    return out.replaceAll('<', '&#60;').replaceAll('>', '&#62;').replaceAll('\r', '&#13;').replaceAll('\n', '&#10;');
  }

  if (out.startsWith('<')) {
    out = '&#60;' + out.slice(1);
  }
  out = escapeWhitespaceAndControls(out);
  if (!hasBalancedParens(out)) {
    out = out.replaceAll('(', '&#40;').replaceAll(')', '&#41;');
  }
  return out;
}

function escapeWhitespaceAndControls(str) {
  let result = '';
  for (const ch of str) {
    const code = ch.codePointAt(0);
    if (code <= 0x20 || code === 0x7f || /\s/.test(ch)) {
      result += `&#${code};`;
    } else {
      result += ch;
    }
  }
  return result;
}

function hasBalancedParens(str) {
  let depth = 0;
  for (const ch of str) {
    if (ch === '(') {
      depth++;
    } else if (ch === ')') {
      if (depth === 0) return false;
      depth--;
    }
  }
  return depth === 0;
}

// ── Path resolution & FS helpers ─────────────────────────────────────────

/**
 * Get all markdown files in docs directory, excluding _* directories and files
 * (while still traversing dot-prefixed directories).
 * @param {string} dir
 * @returns {string[]}
 */
function getMarkdownFiles(dir) {
  const root = path.resolve(dir);
  return fs
    .readdirSync(root, { recursive: true, withFileTypes: true })
    .filter((entry) => {
      if (!entry.isFile() || !(entry.name.endsWith('.md') || entry.name.endsWith('.mdx'))) return false;
      const relPath = path.relative(root, path.join(entry.parentPath, entry.name));
      return relPath.split(path.sep).every((segment) => !segment.startsWith('_'));
    })
    .map((entry) => path.join(entry.parentPath, entry.name))
    .sort();
}

/**
 * Resolve a site-relative or relative link path to a file path on disk.
 *
 * @param {string} linkPath - Link path with query and hash already removed.
 * @param {string} sourceFile - Absolute path to the source markdown file.
 * @param {string} [docsRoot] - Docs root directory.
 * @returns {string | null}
 */
function resolveLink(linkPath, sourceFile, docsRoot = DOCS_ROOT) {
  const root = path.resolve(docsRoot);

  // Handle relative paths (including bare .md): resolve from source file's directory
  if (linkPath.startsWith('./') || linkPath.startsWith('../') || (!linkPath.startsWith('/') && linkPath.endsWith('.md'))) {
    const resolved = path.resolve(path.dirname(sourceFile), linkPath);
    if (!resolved.startsWith(root + path.sep) && resolved !== root) return null;
    if (fs.existsSync(resolved) && fs.statSync(resolved).isFile()) return resolved;
    if (fs.existsSync(resolved + '.md')) return resolved + '.md';
    if (fs.existsSync(resolved + '.mdx')) return resolved + '.mdx';
    if (fs.existsSync(resolved) && fs.statSync(resolved).isDirectory()) {
      const indexFile = path.join(resolved, 'index.md');
      const indexMdxFile = path.join(resolved, 'index.mdx');
      if (fs.existsSync(indexFile)) return indexFile;
      if (fs.existsSync(indexMdxFile)) return indexMdxFile;
    }
    return null;
  }

  let checkPath = linkPath;

  // Strip /docs/ prefix if present (legacy absolute links)
  if (checkPath.startsWith('/docs/')) {
    checkPath = checkPath.slice(5);
  }

  if (checkPath.endsWith('/')) {
    const baseName = checkPath.slice(0, -1);
    const asMd = path.join(root, baseName + '.md');
    const asMdx = path.join(root, baseName + '.mdx');
    const asIndex = path.join(root, checkPath, 'index.md');
    const asIndexMdx = path.join(root, checkPath, 'index.mdx');

    if (fs.existsSync(asMd)) return asMd;
    if (fs.existsSync(asMdx)) return asMdx;
    if (fs.existsSync(asIndex)) return asIndex;
    if (fs.existsSync(asIndexMdx)) return asIndexMdx;
    return null;
  }

  const direct = path.join(root, checkPath);
  if (fs.existsSync(direct) && fs.statSync(direct).isFile()) return direct;

  const withMd = direct + '.md';
  if (fs.existsSync(withMd)) return withMd;

  const withMdx = direct + '.mdx';
  if (fs.existsSync(withMdx)) return withMdx;

  if (fs.existsSync(direct) && fs.statSync(direct).isDirectory()) {
    const indexFile = path.join(direct, 'index.md');
    const indexMdxFile = path.join(direct, 'index.mdx');
    if (fs.existsSync(indexFile)) return indexFile;
    if (fs.existsSync(indexMdxFile)) return indexMdxFile;
  }

  return null;
}

/**
 * Search for a file matching a broken link path using parent directory context.
 */
function findFileWithContext(brokenPath, allFiles) {
  const cleanPath = brokenPath.replace(/\/$/, '').replace(/^(\.\.\/|\.\/|\/)+/, '');
  const parts = cleanPath.split('/');
  const lastPart = parts.at(-1);
  const fileName = lastPart.endsWith('.md') ? lastPart : lastPart + '.md';
  const parentDir = parts.length > 1 ? parts.at(-2) : null;

  const matches = [];

  for (const file of allFiles) {
    const fileBaseName = path.basename(file);
    const fileParentDir = path.basename(path.dirname(file));

    if (fileBaseName === fileName) {
      if (parentDir && fileParentDir === parentDir) {
        return [file];
      }
      matches.push(file);
    }

    if (fileBaseName === 'index.md' && fileParentDir === fileName.replace('.md', '')) {
      matches.push(file);
    }
  }

  return matches;
}

/**
 * Convert an absolute file path to a site-relative URL.
 */
function fileToSiteRelative(filePath, docsRoot = DOCS_ROOT) {
  let relative = '/' + path.relative(docsRoot, filePath);
  relative = relative.split(path.sep).join('/');

  if (relative.endsWith('/index.md')) {
    return relative.replace(/\/index\.md$/, '/');
  }
  return relative.replace(/\.md$/, '/');
}

module.exports = {
  applyFixes,
  collectReferenceUsage,
  extractAnchors,
  findDestinationRange,
  formatMarkdownDestination,
  getMarkdownFiles,
  processFile,
  resolveLink,
  stripFrontmatter,
};

if (require.main === module) {
  main();
}
