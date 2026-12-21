/**
 * Tests for SVG diagram HAST helpers and sidebar-derived section labels.
 *
 * Usage: node --test docs-site/test/test-diagrams-and-sidebar.mjs
 */

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { standalone } from '../scripts/export-readme-diagrams.mjs';
import { labelDiagramSvg } from '../src/lib/diagram-svg.mjs';
import { SECTION_LABELS, SIDEBAR, buildSectionLabels } from '../src/sidebar.mjs';

const SAMPLE_SVG = [
  '<svg',
  '  class="bmad-diagram"',
  '  xmlns="http://www.w3.org/2000/svg"',
  '  width="400"',
  '  height="200"',
  '  viewBox="0 0 400 200"',
  '  preserveAspectRatio="xMidYMid meet"',
  '>',
  '  <defs>',
  '    <clipPath id="clip"><rect width="400" height="200" /></clipPath>',
  '    <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7">',
  '      <path d="M 0 0 L 10 5 L 0 10 z" />',
  '    </marker>',
  '  </defs>',
  '  <text fill="var(--dg-accent)">Literal var(--dg-accent) text stays untouched</text>',
  '</svg>',
].join('\n');

describe('labelDiagramSvg (Diagram.astro helper)', () => {
  it('preserves camelCase SVG attributes and escapes aria-label values', () => {
    const out = labelDiagramSvg(SAMPLE_SVG, 'A "quoted" & <safe> diagram');

    assert.equal(out.includes('viewBox="0 0 400 200"'), true);
    assert.equal(out.includes('preserveAspectRatio="xMidYMid meet"'), true);
    assert.equal(out.includes('<clipPath id="clip">'), true);
    assert.equal(out.includes('refX="8"'), true);
    assert.equal(out.includes('markerWidth="7"'), true);
    assert.equal(out.includes('viewbox='), false);
    assert.equal(out.includes('preserveaspectratio='), false);

    // Quotes and ampersands are escaped so attribute boundaries cannot be broken
    assert.equal(out.includes('aria-label="A &#x22;quoted&#x22; &#x26; <safe> diagram"'), true);
    assert.equal(out.includes('aria-label="A "quoted"'), false);
  });

  it('returns the original SVG unchanged when label and describedBy are omitted', () => {
    assert.equal(labelDiagramSvg(SAMPLE_SVG), SAMPLE_SVG);
    assert.equal(labelDiagramSvg(SAMPLE_SVG, ''), SAMPLE_SVG);
  });

  it('sets aria-describedby in SVG space while preserving camelCase attributes', () => {
    const out = labelDiagramSvg(SAMPLE_SVG, undefined, 'diagram-desc-sample');
    assert.equal(out.includes('aria-describedby="diagram-desc-sample"'), true);
    assert.equal(out.includes('viewBox="0 0 400 200"'), true);
    assert.equal(out.includes('preserveAspectRatio="xMidYMid meet"'), true);

    const merged = labelDiagramSvg(out, 'Custom label', 'extra-desc');
    assert.equal(merged.includes('aria-label="Custom label"'), true);
    assert.equal(merged.includes('aria-describedby="diagram-desc-sample extra-desc"'), true);
  });
});

describe('standalone (export-readme-diagrams)', () => {
  it('preserves camelCase SVG attributes, resolves attribute tokens, and injects style + ground rect', () => {
    const out = standalone(SAMPLE_SVG);

    assert.equal(out.includes('viewBox="0 0 400 200"'), true);
    assert.equal(out.includes('preserveAspectRatio="xMidYMid meet"'), true);
    assert.equal(out.includes('<clipPath id="clip">'), true);
    assert.equal(out.includes('refX="8"'), true);
    assert.equal(out.includes('markerWidth="7"'), true);
    assert.equal(out.includes('fill="#7fa0ff"'), true);
    assert.equal(out.includes('<style>'), true);
    assert.equal(out.includes('<rect width="400" height="200" rx="20" fill="#111418" />'), true);
    // Text node contents are not mistakenly mutated
    assert.equal(out.includes('Literal var(--dg-accent) text stays untouched'), true);
  });

  it('throws on missing dimensions or unknown design tokens', () => {
    assert.throws(() => standalone('<svg viewBox="0 0 10 10"></svg>'), /intrinsic width and height/);
    assert.throws(
      () => standalone('<svg width="10" height="10"><rect fill="var(--dg-nonexistent)" /></svg>'),
      /unknown token: --dg-nonexistent/,
    );
  });
});

describe('sidebar section labels', () => {
  it('derives all expected section eyebrow labels directly from Starlight SIDEBAR config', () => {
    assert.deepEqual(SECTION_LABELS, {
      start: 'Start',
      scenarios: 'Scenarios',
      clarify: 'Clarify',
      plan: 'Plan',
      build: 'Build and Verify',
      learn: 'Learn and Adjust',
      tips: 'Pro Tips',
      agents: 'Agents',
      'existing-codebases': 'Existing Codebases',
      customize: 'Customize and Extend',
      founder: 'Founder',
      creative: 'Creative',
      toolsmith: 'Toolsmith',
      reference: 'Reference',
    });
    assert.equal('index' in SECTION_LABELS, false);
    assert.equal(Array.isArray(SIDEBAR), true);
  });

  it('handles nested groups, autogenerate directories, and external-only groups', () => {
    const labels = buildSectionLabels([
      { label: 'Top', items: [{ slug: 'index' }, { slug: 'top/page' }] },
      { label: 'Nested', items: [{ label: 'Sub', items: [{ slug: 'nested/deep' }] }] },
      { label: 'Auto', items: [{ autogenerate: { directory: 'auto/sub' } }] },
      { label: 'External', items: [{ link: 'https://example.com' }] },
    ]);

    assert.deepEqual(labels, {
      top: 'Top',
      nested: 'Nested',
      auto: 'Auto',
    });
  });
});
