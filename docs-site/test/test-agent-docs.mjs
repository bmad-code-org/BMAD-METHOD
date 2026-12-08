/**
 * Tests for the Dual HTML + Lossless Plain-Text docs pipeline (`src/lib/agent-docs.mjs`
 * and `scripts/check-agent-docs.mjs`).
 *
 * Usage: node --test docs-site/test/test-agent-docs.mjs
 */

import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, it } from 'node:test';

import { verifyAgentDocs } from '../scripts/check-agent-docs.mjs';
import {
  buildDocsIndex,
  buildTipsCatalogMarkdown,
  convertDocToAgentMarkdown,
  getDocsIndexHref,
  getMarkdownTwinHref,
  getMarkdownTwinRelativePath,
  isDocPageId,
} from '../src/lib/agent-docs.mjs';

function makeTempProject() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'bmad-agent-docs-'));
  const siteRoot = path.join(root, 'docs-site');
  const docsRoot = path.join(root, 'docs');
  fs.mkdirSync(path.join(siteRoot, 'src', 'diagrams'), { recursive: true });
  fs.mkdirSync(path.join(siteRoot, 'public', 'img'), { recursive: true });
  fs.mkdirSync(path.join(docsRoot, 'images'), { recursive: true });
  fs.mkdirSync(path.join(docsRoot, 'start'), { recursive: true });
  return { root, siteRoot, docsRoot };
}

describe('agent-docs pipeline', () => {
  it('computes .md twin relative paths and hrefs with root and subpath bases', () => {
    assert.equal(getMarkdownTwinRelativePath(''), 'index.md');
    assert.equal(getMarkdownTwinRelativePath('index'), 'index.md');
    assert.equal(getMarkdownTwinRelativePath('start/how-bmad-works'), 'start/how-bmad-works.md');
    assert.equal(getMarkdownTwinHref('', '/'), '/index.md');
    assert.equal(getMarkdownTwinHref('start/how-bmad-works', '/'), '/start/how-bmad-works.md');
    assert.equal(getMarkdownTwinHref('start/how-bmad-works', '/BMAD-METHOD/'), '/BMAD-METHOD/start/how-bmad-works.md');
    assert.equal(getDocsIndexHref('/BMAD-METHOD'), '/BMAD-METHOD/docs-index.txt');
    assert.equal(isDocPageId('start/how-bmad-works'), true);
    assert.equal(isDocPageId(''), true);
    assert.equal(isDocPageId('404'), false);
    assert.equal(isDocPageId('_STYLE_GUIDE'), false);
  });

  it('converts markdown with diagrams, asides, tabs, details, code fences, and internal links cleanly', () => {
    const { root, siteRoot, docsRoot } = makeTempProject();
    try {
      fs.writeFileSync(path.join(siteRoot, 'src', 'diagrams', 'build-run.txt'), 'Diagram: Build run\n\n1. Plan -> 2. Build\n');
      fs.writeFileSync(path.join(docsRoot, 'images', 'overview.txt'), 'Diagram: Raster overview\n\nA -> B\n');

      const raw = `---
title: 'How BMad Works'
description: Clear explanation of BMad.
---
import { Tabs, TabItem } from '@astrojs/starlight/components';

Intro with inline code \`<svg>\` and link to [Install](./install-bmad.md#setup) and [Home](../index.md).

![Build diagram](/diagrams/build-run.svg)

![Overview](../images/overview.jpg)

:::tip[Quick Start]
Run this command:

\`\`\`bash wrap
npx bmad-method
\`\`\`
:::

<Tabs>
<TabItem label="Claude Code">
Run \`/bmad setup\` in Claude Code.
</TabItem>
<TabItem label="Codex">
Run \`$bmad setup\` in Codex.
</TabItem>
</Tabs>

<details>
<summary>Cursor</summary>

Register the plugin marketplace.

</details>

<svg viewBox="0 0 10 10"><rect width="10" height="10" /></svg>
`;

      const result = convertDocToAgentMarkdown(raw, {
        siteRoot,
        docsRoot,
        sourceFilePath: path.join(docsRoot, 'start', 'how-bmad-works.md'),
        entryId: 'start/how-bmad-works',
        basePath: '/',
        siteOrigin: 'https://docs.bmad-method.org',
      });

      assert.equal(result.title, 'How BMad Works');
      assert.equal(result.description, 'Clear explanation of BMad.');
      assert.match(result.markdown, /^# How BMad Works/);
      assert.match(result.markdown, /> Clear explanation of BMad\./);
      assert.match(result.markdown, /Source: https:\/\/docs\.bmad-method\.org\/start\/how-bmad-works\//);
      assert.match(result.markdown, /Diagram: Build run/);
      assert.match(result.markdown, /1\. Plan -> 2\. Build/);
      assert.match(result.markdown, /Diagram: Raster overview/);
      assert.match(result.markdown, /\[Install\]\(\/start\/install-bmad\.md#setup\)/);
      assert.match(result.markdown, /\[Home\]\(\/index\.md\)/);
      assert.match(result.markdown, /> \[!TIP\] Quick Start/);
      assert.match(result.markdown, /```bash\n> npx bmad-method\n> ```/);
      assert.match(result.markdown, /#### Claude Code/);
      assert.match(result.markdown, /#### Codex/);
      assert.match(result.markdown, /#### Cursor/);
      assert.equal(result.markdown.includes('import { Tabs'), false);
      assert.equal(result.markdown.includes('<Tabs'), false);
      assert.equal(result.markdown.includes('<TabItem'), false);
      assert.equal(result.markdown.includes('<details>'), false);
      assert.equal(result.markdown.includes(':::tip'), false);
      assert.equal(result.markdown.includes('<svg viewBox'), false);
      assert.equal(result.markdown.includes('`<svg>`'), true);
      assert.equal(result.markdown.includes('/diagrams/build-run.svg'), false);
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });

  it('builds docs-index.txt ordered by sidebar sections with remaining pages grouped', () => {
    const index = buildDocsIndex(
      [
        { entryId: '', title: 'Welcome', description: 'Start here.', mdHref: '/index.md' },
        { entryId: 'start/how-bmad-works', title: 'How BMad Works', description: 'Overview.', mdHref: '/start/how-bmad-works.md' },
        { entryId: 'reference/config', title: 'Configuration', description: 'All keys.', mdHref: '/reference/config.md' },
      ],
      {
        siteUrl: 'https://docs.bmad-method.org',
        sidebar: [
          { label: 'Start', items: [{ slug: 'index' }, { slug: 'start/how-bmad-works' }] },
          { label: 'Reference', items: [{ autogenerate: { directory: 'reference' } }] },
        ],
      },
    );

    assert.match(index, /Base URL: https:\/\/docs\.bmad-method\.org/);
    assert.match(index, /Pages: 3/);
    assert.match(
      index,
      /## Start\n\n- \[Welcome\]\(\/index\.md\): Start here\.\n- \[How BMad Works\]\(\/start\/how-bmad-works\.md\): Overview\./,
    );
    assert.match(index, /## Reference\n\n- \[Configuration\]\(\/reference\/config\.md\): All keys\./);
  });

  it('parses tip metadata (tags, contributor, validated) and formats Pro Tips catalog markdown', () => {
    const { root, siteRoot, docsRoot } = makeTempProject();
    try {
      const tipRaw = `---
title: Steer Any Skill Inline
description: Combine natural-language instructions with V7 mode keywords.
tags:
  - steering
  - routing
contributor: Brian & Darq
validated: v7.1+
---

Use explicit mode keywords in chat.
`;
      const converted = convertDocToAgentMarkdown(tipRaw, {
        siteRoot,
        docsRoot,
        sourceFilePath: path.join(docsRoot, 'tips', 'inline-steering.md'),
        entryId: 'tips/inline-steering',
        basePath: '/',
        siteOrigin: 'https://docs.bmad-method.org',
      });

      assert.deepEqual(converted.tags, ['steering', 'routing']);
      assert.equal(converted.contributor, 'Brian & Darq');
      assert.equal(converted.validated, 'v7.1+');
      assert.match(converted.markdown, /Validated: v7\.1\+ \| Contributor: Brian & Darq \| Tags: steering, routing/);

      const catalog = buildTipsCatalogMarkdown([
        {
          title: converted.title,
          description: converted.description,
          mdHref: '/tips/inline-steering.md',
          validated: converted.validated,
          contributor: converted.contributor,
          tags: converted.tags,
        },
      ]);
      assert.match(catalog, /## All Pro Tips \(1\)/);
      assert.match(catalog, /### \[Steer Any Skill Inline\]\(\/tips\/inline-steering\.md\)/);
      assert.match(catalog, /Validated: v7\.1\+ \| Contributor: Brian & Darq \| Tags: steering, routing/);
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });

  it('verifyAgentDocs passes on valid output and catches missing sidecars, missing twins, and raw <svg>', () => {
    const { root, siteRoot } = makeTempProject();
    const distDir = path.join(siteRoot, 'dist');
    try {
      fs.writeFileSync(path.join(siteRoot, 'src', 'diagrams', 'flow.svg'), '<svg class="bmad-diagram"></svg>');
      fs.writeFileSync(path.join(siteRoot, 'src', 'diagrams', 'flow.txt'), 'Diagram: Flow\n');

      fs.mkdirSync(path.join(distDir, 'start', 'how'), { recursive: true });
      fs.writeFileSync(
        path.join(distDir, 'index.html'),
        '<html><head><link rel="alternate" type="text/markdown" href="/index.md"></head><body>Home</body></html>',
      );
      fs.writeFileSync(path.join(distDir, 'index.md'), '# Home\n\nWelcome.\n');

      fs.writeFileSync(
        path.join(distDir, 'start', 'how', 'index.html'),
        '<html><head><link rel="alternate" type="text/markdown" href="/start/how.md"></head><body><figure><svg class="bmad-diagram" aria-describedby="diagram-desc-flow"></svg><div class="sr-only" id="diagram-desc-flow">Diagram: Flow</div></figure></body></html>',
      );
      fs.writeFileSync(path.join(distDir, 'start', 'how.md'), '# How\n\n```text\nDiagram: Flow\n```\n');
      fs.writeFileSync(path.join(distDir, 'docs-index.txt'), '# Index\n\n- [Home](/index.md)\n- [How](/start/how.md)\n');

      const ok = verifyAgentDocs({ siteRoot, distDir, basePath: '/' });
      assert.equal(ok.svgCount, 1);
      assert.equal(ok.routeCount, 2);
      assert.equal(ok.indexEntryCount, 2);

      // Inject raw <svg> into .md twin and verify failure
      fs.writeFileSync(path.join(distDir, 'start', 'how.md'), '# How\n\n<svg></svg>\n');
      assert.throws(() => verifyAgentDocs({ siteRoot, distDir, basePath: '/' }), /Raw <svg> tag found in \.md twin/);

      // Restore .md twin, remove sidecar, and verify failure
      fs.writeFileSync(path.join(distDir, 'start', 'how.md'), '# How\n\nClean.\n');
      fs.rmSync(path.join(siteRoot, 'src', 'diagrams', 'flow.txt'));
      assert.throws(() => verifyAgentDocs({ siteRoot, distDir, basePath: '/' }), /Missing diagram sidecar: src\/diagrams\/flow\.txt/);
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });
});
