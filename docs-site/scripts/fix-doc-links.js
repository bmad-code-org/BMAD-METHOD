/**
 * Fix Documentation Links
 *
 * Converts relative markdown links to repo-relative paths with .md extension.
 * This ensures links work both in GitHub and on the Astro/Starlight site
 * (the rehype plugin transforms /docs/path/file.md → /path/file/ at build time).
 *
 * Uses `unified` + `remark-parse` + `remark-gfm` AST with character-offset splicing
 * so links inside fenced code blocks (backticks or tildes) and inline code spans are
 * never modified, and unrelated markdown formatting is preserved byte-for-byte.
 *
 * - ./file.md → /docs/current/path/file.md
 * - ../other/file.md → /docs/resolved/path/file.md
 * - /path/file/ → /docs/path/file.md (or /docs/path/file/index.md if it's a directory)
 *
 * Usage:
 *   node docs-site/scripts/fix-doc-links.js           # Dry run (shows what would change)
 *   node docs-site/scripts/fix-doc-links.js --write   # Actually write changes
 */

const fs = require('node:fs');
const path = require('node:path');
const { unified } = require('unified');
const remarkParse = require('remark-parse').default;
const remarkGfm = require('remark-gfm').default;
const { visit } = require('unist-util-visit');
const { isExternalHref, splitHref } = require('../src/lib/url-parts.mjs');
const { collectReferenceUsage, findDestinationRange, formatMarkdownDestination, stripFrontmatter } = require('./validate-doc-links.js');

const DOCS_ROOT = path.resolve(__dirname, '../../docs');
const DRY_RUN = !process.argv.includes('--write');

const markdownParser = unified().use(remarkParse).use(remarkGfm);

// ── Main ─────────────────────────────────────────────────────────────────

function main() {
  console.log(`\nScanning docs in: ${DOCS_ROOT}`);
  console.log(`Mode: ${DRY_RUN ? 'DRY RUN (use --write to apply changes)' : 'WRITE MODE'}\n`);

  const files = getMarkdownFiles(DOCS_ROOT);
  console.log(`Found ${files.length} markdown files (excluding _* paths)\n`);

  let totalChanges = 0;
  let filesChanged = 0;
  const brokenLinks = [];

  for (const filePath of files) {
    const relativePath = path.relative(DOCS_ROOT, filePath);
    const result = processFile(filePath, DOCS_ROOT);

    if (result.changed) {
      filesChanged++;
      totalChanges += result.changes.length;

      console.log(`\n${relativePath}`);
      for (const change of result.changes) {
        const isValid = validateLink(change.to, DOCS_ROOT);
        const status = isValid ? '  ' : '! ';

        console.log(`${status}  ${change.from}`);
        console.log(`    -> ${change.to}`);

        if (!isValid) {
          brokenLinks.push({
            file: relativePath,
            link: change.to,
            original: change.from,
          });
        }
      }

      if (!DRY_RUN) {
        fs.writeFileSync(filePath, result.updated, 'utf-8');
      }
    }
  }

  console.log(`\n${'─'.repeat(60)}`);
  console.log(`\nSummary:`);
  console.log(`   Files scanned: ${files.length}`);
  console.log(`   Files with changes: ${filesChanged}`);
  console.log(`   Total link updates: ${totalChanges}`);

  if (brokenLinks.length > 0) {
    console.log(`\n!  Potential broken links (${brokenLinks.length}):`);
    for (const bl of brokenLinks) {
      console.log(`   ${bl.file}: ${bl.link}`);
    }
  }

  if (DRY_RUN && totalChanges > 0) {
    console.log(`\nRun with --write to apply these changes`);
  }

  console.log('');
}

// ── File processing ──────────────────────────────────────────────────────

/**
 * Process a single markdown file using remark AST and offset splicing so
 * links inside fenced code blocks or inline code spans are untouched and
 * unrelated markdown is never reformatted.
 *
 * @param {string} filePath - Absolute path to the file.
 * @param {string} [docsRoot] - Docs root directory.
 * @returns {{ changed: boolean, original: string, updated: string, changes: Array<{ from: string, to: string }> }}
 */
function processFile(filePath, docsRoot = DOCS_ROOT) {
  const original = fs.readFileSync(filePath, 'utf-8');
  return rewriteMarkdownLinks(original, filePath, docsRoot);
}

/**
 * Rewrite relative and site-relative markdown links in `original` to repo-relative
 * `/docs/...md` form using character-offset splicing from `remark-parse` positions.
 *
 * @param {string} original
 * @param {string} filePath
 * @param {string} [docsRoot]
 * @returns {{ changed: boolean, original: string, updated: string, changes: Array<{ from: string, to: string }> }}
 */
function rewriteMarkdownLinks(original, filePath, docsRoot = DOCS_ROOT) {
  const { body, offset: bodyOffset } = stripFrontmatter(original);
  const tree = markdownParser.parse(body);
  const { linkRefIds, imageRefIds } = collectReferenceUsage(tree);

  const changes = [];
  const edits = [];

  visit(tree, ['link', 'definition'], (node) => {
    if (node.type === 'definition') {
      if (node.label?.startsWith('^')) return;
      if (imageRefIds.has(node.identifier) && !linkRefIds.has(node.identifier)) return;
    }

    const href = node.url;
    if (!href) return;

    const newHref = convertToRepoRelative(href, filePath, docsRoot);
    if (newHref === null || newHref === href) return;

    const range = findDestinationRange(original, node, bodyOffset);
    if (!range) return;

    const serialized = formatMarkdownDestination(newHref, { angleBracketed: range.angleBracketed });
    changes.push({ from: href, to: newHref });
    edits.push({ start: range.start, end: range.end, replacement: serialized });
  });

  // Splice from highest offset to lowest so earlier offsets stay valid
  let updated = original;
  for (const edit of edits.sort((a, b) => b.start - a.start)) {
    updated = updated.slice(0, edit.start) + edit.replacement + updated.slice(edit.end);
  }

  return {
    changed: changes.length > 0,
    original,
    updated,
    changes,
  };
}

/**
 * Convert a markdown link href to a repo-relative path with `.md` extension.
 *
 * @param {string} href - The original href (e.g., "./file.md", "/path/to/page/", "/path/to/page/#anchor")
 * @param {string} currentFilePath - Absolute path to the file containing this link
 * @param {string} [docsRoot] - Docs root directory
 * @returns {string|null} - Repo-relative path (e.g., "/docs/path/to/file.md"), or null if shouldn't be converted
 */
function convertToRepoRelative(href, currentFilePath, docsRoot = DOCS_ROOT) {
  const root = path.resolve(docsRoot);

  // Skip external links (including protocol-relative URLs like //cdn.example.com)
  if (isExternalHref(href)) {
    return null;
  }

  // Skip anchor-only links
  if (href.startsWith('#')) {
    return null;
  }

  const { pathname: pathPortion, search: query, hash: anchor } = splitHref(href);

  // Skip query-only links
  if (!pathPortion) {
    return null;
  }

  // Skip non-documentation links (images, external assets, etc.)
  const ext = path.extname(pathPortion).toLowerCase();
  if (ext && ext !== '.md' && !pathPortion.endsWith('/')) {
    return null;
  }

  // Check if original path ends with / (directory reference) BEFORE path.join normalizes it
  const isDirectoryPath = pathPortion.endsWith('/');

  let absolutePath;
  if (pathPortion.startsWith('/docs/')) {
    absolutePath = path.join(root, pathPortion.slice('/docs/'.length));
  } else if (pathPortion.startsWith('/')) {
    absolutePath = path.join(root, pathPortion);
  } else {
    absolutePath = path.resolve(path.dirname(currentFilePath), pathPortion);
  }

  // Convert to repo-relative path (with /docs/ prefix)
  let repoRelative = '/docs/' + path.relative(root, absolutePath);
  repoRelative = repoRelative.split(path.sep).join('/');

  // If original path was a directory reference (ended with /), check for index.md or file.md
  if (isDirectoryPath) {
    const relativeDir = repoRelative.slice(6);
    const normalizedDir = relativeDir === '' || relativeDir === '.' ? '' : relativeDir;
    const indexPath = path.join(root, normalizedDir, 'index.md');
    const filePath = normalizedDir ? path.join(root, normalizedDir + '.md') : null;

    if (fs.existsSync(indexPath)) {
      repoRelative = repoRelative.endsWith('/') ? repoRelative + 'index.md' : repoRelative + '/index.md';
    } else if (filePath && fs.existsSync(filePath)) {
      repoRelative = repoRelative + '.md';
    } else {
      repoRelative = repoRelative.endsWith('/') ? repoRelative + 'index.md' : repoRelative + '/index.md';
    }
  } else if (!repoRelative.endsWith('.md')) {
    repoRelative = repoRelative + '.md';
  }

  return repoRelative + query + anchor;
}

// ── Leaf helpers ─────────────────────────────────────────────────────────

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
      if (!entry.isFile() || !entry.name.endsWith('.md')) return false;
      const relPath = path.relative(root, path.join(entry.parentPath, entry.name));
      return relPath.split(path.sep).every((segment) => !segment.startsWith('_'));
    })
    .map((entry) => path.join(entry.parentPath, entry.name))
    .sort();
}

/**
 * Validate that a repo-relative link points to an existing file.
 */
function validateLink(repoRelativePath, docsRoot = DOCS_ROOT) {
  const root = path.resolve(docsRoot);
  const { pathname: checkPath } = splitHref(repoRelativePath);
  const relativePath = checkPath.startsWith('/docs/') ? checkPath.slice(6) : checkPath.slice(1);
  return fs.existsSync(path.join(root, relativePath));
}

module.exports = {
  convertToRepoRelative,
  getMarkdownFiles,
  processFile,
  rewriteMarkdownLinks,
  validateLink,
};

if (require.main === module) {
  main();
}
