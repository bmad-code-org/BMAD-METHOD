/**
 * Tests for AST-based documentation link validation and offset-splicing link fixing.
 *
 * Usage: node --test docs-site/test/test-doc-links.mjs
 */

import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, it } from 'node:test';
import fixDocLinks from '../scripts/fix-doc-links.js';
import validateDocLinks from '../scripts/validate-doc-links.js';

const { applyFixes, extractAnchors, getMarkdownFiles, processFile } = validateDocLinks;
const { rewriteMarkdownLinks } = fixDocLinks;

function withDocsFixture(files, run) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'bmad-doc-links-'));
  try {
    for (const [relativePath, content] of Object.entries(files)) {
      const fullPath = path.join(root, relativePath);
      fs.mkdirSync(path.dirname(fullPath), { recursive: true });
      fs.writeFileSync(fullPath, content, 'utf-8');
    }
    return run(root);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

describe('extractAnchors (remark-parse + github-slugger)', () => {
  it('ignores # comments inside 3-backtick, 4-backtick, and tilde fenced code blocks', () => {
    const md = [
      '---',
      'title: Code Blocks',
      '---',
      '',
      '# Real Heading',
      '',
      '```bash',
      '# Not a heading in backticks',
      '```',
      '',
      '````markdown',
      '## Not a heading in 4 backticks',
      '````',
      '',
      '~~~sh',
      '### Not a heading in tildes',
      '~~~',
      '',
    ].join('\n');

    const anchors = extractAnchors(md);
    assert.deepEqual([...anchors], ['real-heading']);
  });

  it('matches GitHub heading slugs with emojis, inline code, and duplicate -1/-2 suffixes', () => {
    const md = ['## 🚀 Quick Start', '## Using `npm test`', '## Setup', '## Setup', '## Setup'].join('\n');

    const anchors = extractAnchors(md);
    assert.equal(anchors.has('-quick-start'), true);
    assert.equal(anchors.has('using-npm-test'), true);
    assert.equal(anchors.has('setup'), true);
    assert.equal(anchors.has('setup-1'), true);
    assert.equal(anchors.has('setup-2'), true);
  });
});

describe('validate-doc-links', () => {
  it('ignores links inside 4-backtick fences, tilde fences, and inline code spans', () => {
    withDocsFixture(
      {
        'guide/page.md': [
          '---',
          'title: Test',
          '---',
          '',
          'Inline `[fake](./missing.md)` should be ignored.',
          '',
          '````md',
          '[also fake](./missing-2.md)',
          '````',
          '',
          '~~~md',
          '[tilde fake](./missing-3.md)',
          '~~~',
          '',
          'Static asset with query: [logo](/img/logo.png?v=2)',
          '',
        ].join('\n'),
      },
      (docsRoot) => {
        const { issues } = processFile(path.join(docsRoot, 'guide/page.md'), { docsRoot });
        assert.deepEqual(issues, []);
      },
    );
  });

  it('validates duplicate heading anchors and reports broken anchors', () => {
    withDocsFixture(
      {
        'guide/target.md': '# Target\n\n## Setup\n\n## Setup\n\n```sh\n# fake-comment\n```\n',
        'guide/source.md': ['[first](./target.md#setup)', '[second](./target.md#setup-1)', '[comment](./target.md#fake-comment)'].join(
          '\n',
        ),
      },
      (docsRoot) => {
        const { issues } = processFile(path.join(docsRoot, 'guide/source.md'), { docsRoot });
        assert.equal(issues.length, 1);
        assert.equal(issues[0].type, 'broken-anchor');
        assert.equal(issues[0].anchor, 'fake-comment');
      },
    );
  });

  it('auto-fixes broken links via offset splicing without touching code blocks or formatting', () => {
    withDocsFixture(
      {
        'start/install.md': '# Install\n',
        'guide/page.md': [
          '---',
          'title: Page',
          '---',
          '',
          '*   Custom list spacing with [Install](/old/install/ "Install Title")',
          '',
          '```md',
          '[Install](/old/install/)',
          '```',
          '',
        ].join('\n'),
      },
      (docsRoot) => {
        const filePath = path.join(docsRoot, 'guide/page.md');
        const { content, issues } = processFile(filePath, { docsRoot });
        assert.equal(issues.length, 1);
        assert.equal(issues[0].status, 'auto-fixable');
        assert.equal(issues[0].suggestedFix, '/start/install/');

        const fixed = applyFixes(content, issues);
        assert.equal(fixed.includes('*   Custom list spacing with [Install](/start/install/ "Install Title")'), true);
        assert.equal(fixed.includes('```md\n[Install](/old/install/)\n```'), true);
      },
    );
  });

  it('skips underscore-prefixed files and directories recursively via fs.globSync', () => {
    withDocsFixture(
      {
        'index.md': '# Home',
        '_STYLE_GUIDE.md': '# Style',
        'start/a.md': '# A',
        'start/_draft.md': '# Draft',
        '_internal/secret.md': '# Secret',
        'start/_nested/hidden.md': '# Hidden',
      },
      (docsRoot) => {
        const rels = getMarkdownFiles(docsRoot).map((f) => path.relative(docsRoot, f).split(path.sep).join('/'));
        assert.deepEqual(rels, ['index.md', 'start/a.md']);
      },
    );
  });
});

describe('fix-doc-links offset splicing', () => {
  it('rewrites relative links without reformatting unrelated markdown or touching code spans/fences', () => {
    withDocsFixture(
      {
        'guide/sibling.md': '# Sibling',
        'other/page.md': '# Other',
        'guide/intro.md': '',
      },
      (docsRoot) => {
        const introPath = path.join(docsRoot, 'guide/intro.md');
        const original = [
          '---',
          'title:   Untouched   Frontmatter',
          '---',
          '',
          'Paragraph with   extra   spaces and [sibling](./sibling.md?v=1#top "My Title") plus `code [nope](./sibling.md)`.',
          '',
          '*   Item with [parent](../other/page.md) and [![img](/img/a.png)](./sibling.md)',
          '',
          '~~~~md',
          '[in tilde fence](./sibling.md)',
          '~~~~',
          '',
          '[ref]: ./sibling.md "Ref Title"',
          '',
        ].join('\n');

        const result = rewriteMarkdownLinks(original, introPath, docsRoot);
        assert.equal(result.changed, true);
        assert.equal(result.changes.length, 4);

        const expected = [
          '---',
          'title:   Untouched   Frontmatter',
          '---',
          '',
          'Paragraph with   extra   spaces and [sibling](/docs/guide/sibling.md?v=1#top "My Title") plus `code [nope](./sibling.md)`.',
          '',
          '*   Item with [parent](/docs/other/page.md) and [![img](/img/a.png)](/docs/guide/sibling.md)',
          '',
          '~~~~md',
          '[in tilde fence](./sibling.md)',
          '~~~~',
          '',
          '[ref]: /docs/guide/sibling.md "Ref Title"',
          '',
        ].join('\n');

        assert.equal(result.updated, expected);
      },
    );
  });
});
