/**
 * Tests for the redirect validator and shared redirect map resolver.
 *
 * Usage: node --test docs-site/test/test-validate-redirects.mjs
 */

import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, it } from 'node:test';
import { findRedirectProblems, normalizeRedirects, validateRedirects } from '../scripts/validate-redirects.mjs';
import { REDIRECTS, resolveRedirects } from '../src/redirects.mjs';

const SAMPLE_REDIRECTS = {
  '/old/page': 'new/page/',
};

function makeFixture(files) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'bmad-redirects-'));
  for (const [relativePath, content] of Object.entries(files)) {
    const fullPath = path.join(root, relativePath);
    fs.mkdirSync(path.dirname(fullPath), { recursive: true });
    fs.writeFileSync(fullPath, content);
  }
  return { root, docsDir: path.join(root, 'docs'), siteDir: path.join(root, 'site') };
}

function withFixture(files, run) {
  const { root, docsDir, siteDir } = makeFixture(files);
  try {
    return run({ docsDir, siteDir });
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

describe('normalizeRedirects', () => {
  it('normalizes string redirect entries relative to the base path', () => {
    assert.deepEqual(normalizeRedirects(SAMPLE_REDIRECTS), [{ from: '/old/page', to: 'new/page/' }]);
  });

  it('supports Astro object redirect syntax { status, destination }', () => {
    const entries = normalizeRedirects({
      '/moved/permanently': { status: 301, destination: 'new/page/' },
      '/moved/leading-slash': { status: 302, destination: '/other/page/' },
    });
    assert.deepEqual(entries, [
      { from: '/moved/permanently', to: 'new/page/' },
      { from: '/moved/leading-slash', to: 'other/page/' },
    ]);
  });

  it('rejects a source path missing a leading slash', () => {
    assert.throws(() => normalizeRedirects({ 'old/page': 'new/page/' }), /must start with "\/"/);
  });

  it('rejects an invalid redirect target', () => {
    assert.throws(() => normalizeRedirects({ '/old/page': 42 }), /Invalid redirect target/);
    assert.throws(() => normalizeRedirects({ '/old/page': { status: '301', destination: 'new/page/' } }), /Invalid redirect status/);
  });

  it('normalizes the production REDIRECTS map cleanly', () => {
    const entries = normalizeRedirects(REDIRECTS);
    assert.ok(entries.length > 0);
  });
});

describe('resolveRedirects', () => {
  it('prepends basePath to both string and object redirect destinations', () => {
    const resolved = resolveRedirects('/BMAD-METHOD/', {
      '/a': 'start/install-bmad/',
      '/b': { status: 301, destination: 'build/build-a-change/' },
      '/c': { status: 302, destination: '/plan/write-a-prd/' },
    });

    assert.deepEqual(resolved, {
      '/a': '/BMAD-METHOD/start/install-bmad/',
      '/b': { status: 301, destination: '/BMAD-METHOD/build/build-a-change/' },
      '/c': { status: 302, destination: '/BMAD-METHOD/plan/write-a-prd/' },
    });
  });
});

describe('findRedirectProblems and validateRedirects', () => {
  it('passes when string and object targets are built pages and sources are gone', () => {
    const map = {
      '/old/page': 'new/page/',
      '/old/object': { status: 301, destination: 'new/page/' },
    };
    withFixture(
      {
        'site/new/page/index.html': '<html></html>',
      },
      (dirs) => {
        assert.deepEqual(findRedirectProblems(map, dirs), []);
        assert.equal(validateRedirects(dirs, map), 2);
      },
    );
  });

  it('reports a target that was not built', () => {
    withFixture({}, (dirs) =>
      assert.deepEqual(findRedirectProblems(SAMPLE_REDIRECTS, dirs), ['/old/page -> new/page/: target was not built']),
    );
  });

  it('reports a target that is itself a redirect', () => {
    withFixture(
      {
        'site/new/page/index.html': '<meta http-equiv="refresh" content="0;url=/elsewhere/">',
      },
      (dirs) => assert.deepEqual(findRedirectProblems(SAMPLE_REDIRECTS, dirs), ['/old/page -> new/page/: target is itself a redirect']),
    );
  });

  it('reports a source that still exists as a doc page', () => {
    withFixture(
      {
        'docs/old/page.md': '# old',
        'site/new/page/index.html': '<html></html>',
      },
      (dirs) =>
        assert.deepEqual(findRedirectProblems(SAMPLE_REDIRECTS, dirs), ['/old/page -> new/page/: source still exists as a doc page']),
    );
  });
});
