/**
 * Section eyebrow, footer links, and the sidebar log on a built English site.
 *
 * Usage: node --test docs-site/test/test-built-pages.mjs
 * Requires a prior `npm run build` so docs-site/dist exists.
 */

import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { describe, it } from 'node:test';
import { fileURLToPath } from 'node:url';
import { getSiteUrl } from '../src/lib/site-url.mjs';

const siteRoot = join(dirname(fileURLToPath(import.meta.url)), '..');
const dist = join(siteRoot, 'dist');
const pathname = new URL(getSiteUrl()).pathname;
const base = pathname === '/' ? '' : pathname.replace(/\/$/, '');

function page(relativePath) {
  return readFileSync(join(dist, relativePath), 'utf8');
}

describe('built English site pages', () => {
  it('renders section eyebrow, self link, philosophy footer link, agent actions, and accessible diagram on build page', () => {
    const buildPage = page('build/build-a-change/index.html');
    assert.match(buildPage, /<p class="eyebrow[^"]*">Build and Verify<\/p>/);
    assert.equal(buildPage.includes(`href="${base}/build/build-a-change/"`), true);
    assert.equal(buildPage.includes('href="https://www.bmadcode.com/philosophy"'), true);
    assert.equal(buildPage.includes(`type="text/markdown" href="${base}/build/build-a-change.md"`), true);
    assert.equal(buildPage.includes('aria-describedby="diagram-desc-build-run"'), true);
    assert.equal(buildPage.includes('id="diagram-desc-build-run"'), true);
    assert.equal(buildPage.includes('Plain text (.md)'), true);
    assert.equal(buildPage.includes('Copy for Agent'), true);

    const buildMd = page('build/build-a-change.md');
    assert.match(buildMd, /^# /);
    assert.equal(buildMd.includes('Diagram: The bmad-agent-dev run'), true);
    assert.equal(/<svg\b/i.test(buildMd), false);
  });

  it('publishes plain-text twins, accessible home diagram, and docs-index.txt', () => {
    const indexPage = page('index.html');
    assert.equal(indexPage.includes(`type="text/markdown" href="${base}/index.md"`), true);
    assert.equal(indexPage.includes('aria-describedby="diagram-desc-bmad-delivery-loop"'), true);
    assert.equal(indexPage.includes('https://blog.bmadcode.com'), true);
    assert.equal(indexPage.includes('https://blog.bmadcode.com/#/portal/signup'), true);

    const docsIndex = page('docs-index.txt');
    assert.equal(docsIndex.includes(`(${base}/index.md)`), true);
    assert.equal(docsIndex.includes(`(${base}/start/how-bmad-works.md)`), true);
    assert.equal(docsIndex.includes(`(${base}/tips.md)`), true);
    assert.equal(docsIndex.includes(`(${base}/tips/conversational-bmad-routing.md)`), true);
  });

  it('renders Pro Tips wall, tip metadata, Field Guides links, and plain-text tips catalog', () => {
    const tipsHubHtml = page('tips/index.html');
    assert.match(tipsHubHtml, /<p class="eyebrow[^"]*">Pro Tips<\/p>/);
    assert.equal(tipsHubHtml.includes(`type="text/markdown" href="${base}/tips.md"`), true);
    assert.equal(tipsHubHtml.includes('data-tips-wall'), true);
    assert.equal(tipsHubHtml.includes('data-tip-filter="routing"'), true);
    assert.equal(tipsHubHtml.includes('Showing 6 of 6 tips'), true);
    assert.equal(tipsHubHtml.includes('https://blog.bmadcode.com'), true);
    assert.equal(tipsHubHtml.includes('https://blog.bmadcode.com/#/portal/signup'), true);

    const tipsHubMd = page('tips.md');
    assert.match(tipsHubMd, /^# Pro Tips/);
    assert.equal(tipsHubMd.includes('## All Pro Tips (6)'), true);
    assert.equal(tipsHubMd.includes(`(${base}/tips/repo-docs-for-agents.md)`), true);
    assert.equal(tipsHubMd.includes(`(${base}/tips/conversational-bmad-routing.md)`), true);
    assert.equal(tipsHubMd.includes('https://blog.bmadcode.com'), true);
    assert.equal(/<svg\b|<article\b|<button\b/i.test(tipsHubMd), false);

    const tipPageHtml = page('tips/inline-skill-steering-and-modes/index.html');
    assert.match(tipPageHtml, /<p class="eyebrow[^"]*">Pro Tips<\/p>/);
    assert.equal(tipPageHtml.includes('Credit: Brian &amp; Darq'), true);
    assert.equal(tipPageHtml.includes(`type="text/markdown" href="${base}/tips/inline-skill-steering-and-modes.md"`), true);

    const tipPageMd = page('tips/inline-skill-steering-and-modes.md');
    assert.equal(tipPageMd.includes('Validated: v7.1+ | Contributor: Brian & Darq | Tags: steering, routing'), true);
    assert.equal(/<svg\b/i.test(tipPageMd), false);
  });

  it('renders Start eyebrow on start section pages', () => {
    const whyPage = page('start/why-bmad-works-this-way/index.html');
    assert.match(whyPage, /<p class="eyebrow[^"]*">Start<\/p>/);
  });

  it('omits eyebrow and agent twin chrome on pages outside sidebar sections (404)', () => {
    const unknownSection = page('404.html');
    assert.equal(unknownSection.includes('id="_top"'), true);
    assert.equal(unknownSection.includes('class="eyebrow'), false);
    assert.equal(unknownSection.includes('rel="alternate"'), false);
    assert.equal(unknownSection.includes('bmad-agent-actions'), false);
  });

  it('validates English sidebar sections cleanly', () => {
    const sidebar = execFileSync(process.execPath, ['scripts/validate-sidebar-order.js'], {
      cwd: siteRoot,
      encoding: 'utf8',
    });
    assert.equal(sidebar.includes('Translation languages'), false);
    assert.match(sidebar, /English sections: .+/);
  });
});
