/**
 * Rehype Plugin & URL Helper Tests
 *
 * Tests for url-parts, rehype-markdown-links, rehype-base-paths, and
 * rehype-inline-diagrams plugins.
 *
 * Usage: node --test docs-site/test/test-rehype-plugins.mjs
 */

import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, rmSync, utimesSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, it } from 'node:test';

import { isExternalHref, splitHref } from '../src/lib/url-parts.mjs';
import rehypeBasePaths from '../src/rehype-base-paths.js';
import rehypeInlineDiagrams from '../src/rehype-inline-diagrams.js';
import rehypeMarkdownLinks, { detectContentDir } from '../src/rehype-markdown-links.js';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const CONTENT_DIR = '/project/src/content/docs';
const STD_FILE = { path: '/project/src/content/docs/guide/intro.md' };
const STD_OPTS = { contentDir: CONTENT_DIR };
const BASE = '/BMAD-METHOD/';

function transform(tree, file, options = {}) {
  const plugin = rehypeMarkdownLinks(options);
  plugin(tree, file);
  return tree;
}

function transformBase(tree, options = {}) {
  const plugin = rehypeBasePaths(options);
  plugin(tree);
  return tree;
}

function makeAnchorTree(href) {
  return {
    type: 'root',
    children: [
      {
        type: 'element',
        tagName: 'a',
        properties: { href },
        children: [{ type: 'text', value: 'link' }],
      },
    ],
  };
}

function makeElementTree(tagName, properties) {
  return {
    type: 'root',
    children: [
      {
        type: 'element',
        tagName,
        properties: { ...properties },
        children: [],
      },
    ],
  };
}

function getHref(tree) {
  return tree.children[0].properties.href;
}

function getSrc(tree) {
  return tree.children[0].properties.src;
}

function getRawValue(tree) {
  return tree.children[0].value;
}

function makeDiagramFixture() {
  const root = mkdtempSync(join(tmpdir(), 'bmad-diagrams-'));
  mkdirSync(join(root, 'src', 'diagrams'), { recursive: true });
  writeDiagram(root, 'flow', '<svg class="bmad-diagram" viewBox="0 0 10 10"><text>Start</text><text>End</text></svg>');
  return root;
}

function writeDiagram(root, name, svg) {
  writeFileSync(join(root, 'src', 'diagrams', `${name}.svg`), svg);
}

function makeImgTree(src, alt = 'a diagram') {
  return {
    type: 'root',
    children: [{ type: 'element', tagName: 'img', properties: { src, alt }, children: [] }],
  };
}

function inlineDiagrams(tree, filePath, root) {
  const plugin = rehypeInlineDiagrams({ root });
  plugin(tree, { path: filePath });
  return tree;
}

function textValues(tree) {
  const found = [];
  const walk = (node) => {
    if (node.type === 'text') found.push(node.value);
    for (const child of node.children || []) walk(child);
  };
  for (const child of tree.children) walk(child);
  return found;
}

function firstTag(tree) {
  return tree.children[0]?.tagName;
}

// ---------------------------------------------------------------------------
// Test Suites
// ---------------------------------------------------------------------------

describe('url-parts helpers', () => {
  it('splits hrefs with no delimiters, query, hash, or both', () => {
    assert.deepEqual(splitHref('page'), { pathname: 'page', search: '', hash: '', suffix: '' });
    assert.deepEqual(splitHref('page.md?v=1'), { pathname: 'page.md', search: '?v=1', hash: '', suffix: '?v=1' });
    assert.deepEqual(splitHref('page.md#sec'), { pathname: 'page.md', search: '', hash: '#sec', suffix: '#sec' });
    assert.deepEqual(splitHref('page.md?v=1#sec'), { pathname: 'page.md', search: '?v=1', hash: '#sec', suffix: '?v=1#sec' });
    assert.deepEqual(splitHref('page.md#sec?v=1'), { pathname: 'page.md', search: '', hash: '#sec?v=1', suffix: '#sec?v=1' });
    assert.deepEqual(splitHref(''), { pathname: '', search: '', hash: '', suffix: '' });
    assert.deepEqual(splitHref('#top'), { pathname: '', search: '', hash: '#top', suffix: '#top' });
    assert.deepEqual(splitHref('?q=1'), { pathname: '', search: '?q=1', hash: '', suffix: '?q=1' });
    assert.deepEqual(splitHref('./\u00FCber-guide.md?v=1#sec'), {
      pathname: './\u00FCber-guide.md',
      search: '?v=1',
      hash: '#sec',
      suffix: '?v=1#sec',
    });
  });

  it('classifies external, scheme, and protocol-relative hrefs', () => {
    assert.equal(isExternalHref('https://example.com'), true);
    assert.equal(isExternalHref('http://example.com'), true);
    assert.equal(isExternalHref('//cdn.example.com/path'), true);
    assert.equal(isExternalHref('mailto:user@example.com'), true);
    assert.equal(isExternalHref('tel:+15551234567'), true);
    assert.equal(isExternalHref('data:text/html,hello'), true);
    assert.equal(isExternalHref('./sibling.md'), false);
    assert.equal(isExternalHref('/docs/guide/page.md'), false);
    assert.equal(isExternalHref('#section'), false);
    assert.equal(isExternalHref('?page=2'), false);
  });
});

describe('detectContentDir helper', () => {
  it('detects standard and nested src/content/docs paths', () => {
    assert.equal(detectContentDir('/project/src/content/docs/guide/intro.md'), '/project/src/content/docs');
    assert.equal(detectContentDir('/some/random/path/file.md'), null);
    assert.equal(detectContentDir('/src/content'), null);
    assert.equal(detectContentDir('/src/content/docs'), '/src/content/docs');
    assert.equal(
      detectContentDir('/a/src/content/docs/nested/src/content/docs/deep/file.md'),
      '/a/src/content/docs/nested/src/content/docs',
    );
    assert.equal(detectContentDir(''), null);
  });
});

describe('rehype-markdown-links', () => {
  it('skips external, non-.md, fragment, query, empty, and uppercase .MD hrefs', () => {
    const unchangedCases = [
      'https://example.com',
      'http://example.com',
      '//cdn.example.com/path',
      'mailto:user@example.com',
      'tel:+15551234567',
      './page.html',
      './doc.pdf',
      './page.mdx',
      '#section',
      '?page=2',
      '',
      '../../../../../../outside.md',
      'page.MD',
      'page.Md',
    ];

    for (const href of unchangedCases) {
      const tree = makeAnchorTree(href);
      transform(tree, STD_FILE, STD_OPTS);
      assert.equal(getHref(tree), href);
    }
  });

  it('ignores non-anchor elements and non-string or missing href properties', () => {
    const divTree = makeElementTree('div', { href: 'page.md' });
    transform(divTree, STD_FILE, STD_OPTS);
    assert.equal(divTree.children[0].properties.href, 'page.md');

    const noPropsTree = { type: 'root', children: [{ type: 'element', tagName: 'a', children: [] }] };
    assert.doesNotThrow(() => transform(noPropsTree, STD_FILE, STD_OPTS));

    for (const nonString of [42, null, undefined]) {
      const tree = makeElementTree('a', { href: nonString });
      transform(tree, STD_FILE, STD_OPTS);
      assert.equal(tree.children[0].properties.href, nonString);
    }

    for (const badPath of [undefined, '']) {
      const tree = makeAnchorTree('sibling.md');
      transform(tree, { path: badPath }, STD_OPTS);
      assert.equal(getHref(tree), 'sibling.md');
    }
  });

  it('throws when content directory cannot be detected and no contentDir option is provided', () => {
    const tree = makeAnchorTree('sibling.md');
    assert.throws(() => transform(tree, { path: '/some/random/path/file.md' }, {}), /Could not detect content directory/);
  });

  it('resolves relative, parent, subdir, and absolute .md links', () => {
    const cases = [
      ['sibling.md', STD_FILE, '/guide/sibling/'],
      ['./sibling.md', STD_FILE, '/guide/sibling/'],
      ['../other/page.md', STD_FILE, '/other/page/'],
      ['../../root-level.md', { path: '/project/src/content/docs/guide/sub/intro.md' }, '/root-level/'],
      ['./sub/deep/page.md', STD_FILE, '/guide/sub/deep/page/'],
      ['/docs/guide/page.md', STD_FILE, '/guide/page/'],
      ['/guide/page.md', STD_FILE, '/guide/page/'],
    ];

    for (const [input, file, expected] of cases) {
      const tree = makeAnchorTree(input);
      transform(tree, file, STD_OPTS);
      assert.equal(getHref(tree), expected);
    }
  });

  it('normalizes index.md links to directory URLs', () => {
    const rootFile = { path: '/project/src/content/docs/intro.md' };
    const cases = [
      ['index.md', STD_FILE, '/guide/'],
      ['./sub/index.md', STD_FILE, '/guide/sub/'],
      ['../index.md', STD_FILE, '/'],
      ['index.md', rootFile, '/'],
      ['/docs/index.md', STD_FILE, '/'],
    ];

    for (const [input, file, expected] of cases) {
      const tree = makeAnchorTree(input);
      transform(tree, file, STD_OPTS);
      assert.equal(getHref(tree), expected);
    }
  });

  it('preserves query strings and hash fragments', () => {
    const cases = [
      ['page.md#section', '/guide/page/#section'],
      ['page.md?foo=bar', '/guide/page/?foo=bar'],
      ['page.md?foo=bar#section', '/guide/page/?foo=bar#section'],
      ['page.md#section?foo=bar', '/guide/page/#section?foo=bar'],
      ['./page.md?next=https://example.org/', '/guide/page/?next=https://example.org/'],
      ['index.md#top', '/guide/#top'],
    ];

    for (const [input, expected] of cases) {
      const tree = makeAnchorTree(input);
      transform(tree, STD_FILE, STD_OPTS);
      assert.equal(getHref(tree), expected);
    }
  });

  it('prepends normalized base paths without double slashes', () => {
    const cases = [
      ['/', '/guide/page/'],
      ['/BMAD-METHOD/', '/BMAD-METHOD/guide/page/'],
      ['/BMAD-METHOD', '/BMAD-METHOD/guide/page/'],
      ['/org/repo/docs/', '/org/repo/docs/guide/page/'],
    ];

    for (const [base, expected] of cases) {
      const tree = makeAnchorTree('page.md');
      transform(tree, STD_FILE, { ...STD_OPTS, base });
      const href = getHref(tree);
      assert.equal(href, expected);
      assert.equal(href.includes('//'), false);
    }

    const hashTree = makeAnchorTree('page.md#section');
    transform(hashTree, STD_FILE, STD_OPTS);
    const href = getHref(hashTree);
    assert.equal(href[href.indexOf('#') - 1], '/');
  });

  it('handles dotted filenames and Unicode characters', () => {
    const cases = [
      ['v2.0.md', '/guide/v2.0/'],
      ['file.test.md', '/guide/file.test/'],
      ['markdown-guide/foo.md', '/guide/markdown-guide/foo/'],
      ['\u00FCber-guide.md', '/guide/\u00FCber-guide/'],
    ];

    for (const [input, expected] of cases) {
      const tree = makeAnchorTree(input);
      transform(tree, STD_FILE, STD_OPTS);
      assert.equal(getHref(tree), expected);
    }

    const bareMd = makeAnchorTree('.md');
    transform(bareMd, STD_FILE, STD_OPTS);
    assert.notEqual(getHref(bareMd), '.md');
  });
});

describe('rehype-base-paths', () => {
  it('handles base path options consistently', () => {
    const cases = [
      [{}, '/page/'],
      [{ base: '/BMAD-METHOD/' }, '/BMAD-METHOD/page/'],
      [{ base: '/BMAD-METHOD' }, '/BMAD-METHOD/page/'],
      [{ base: '' }, '/page/'],
      [{ base: '/' }, '/page/'],
    ];

    for (const [opts, expected] of cases) {
      const tree = makeAnchorTree('/page/');
      transformBase(tree, opts);
      assert.equal(getHref(tree), expected);
    }
  });

  it('prefixes supported element attributes and leaves unsupported tags untouched', () => {
    const anchorTree = transformBase(makeAnchorTree('/page/'), { base: BASE });
    assert.equal(getHref(anchorTree), '/BMAD-METHOD/page/');

    const srcCases = [
      ['img', '/img/logo.png', '/BMAD-METHOD/img/logo.png'],
      ['script', '/js/app.js', '/js/app.js'],
      ['video', '/media/intro.mp4', '/BMAD-METHOD/media/intro.mp4'],
      ['audio', '/media/clip.mp3', '/BMAD-METHOD/media/clip.mp3'],
      ['iframe', '/embed/widget', '/BMAD-METHOD/embed/widget'],
      ['source', '/media/alt.mp4', '/BMAD-METHOD/media/alt.mp4'],
    ];
    for (const [tag, src, expected] of srcCases) {
      const tree = transformBase(makeElementTree(tag, { src }), { base: BASE });
      assert.equal(getSrc(tree), expected);
    }

    const linkTree = transformBase(makeElementTree('link', { href: '/styles/main.css' }), { base: BASE });
    assert.equal(getHref(linkTree), '/BMAD-METHOD/styles/main.css');

    const areaTree = transformBase(makeElementTree('area', { href: '/map/region' }), { base: BASE });
    assert.equal(getHref(areaTree), '/map/region');
  });

  it('is a no-op with root base /', () => {
    const anchorTree = transformBase(makeAnchorTree('/page/'), { base: '/' });
    assert.equal(getHref(anchorTree), '/page/');

    const imgTree = transformBase(makeElementTree('img', { src: '/img/logo.png' }), { base: '/' });
    assert.equal(getSrc(imgTree), '/img/logo.png');
  });

  it('skips external, protocol-relative, data, fragment, relative, already-prefixed, and .md hrefs', () => {
    const skipped = [
      '//cdn.example.com/path',
      'https://example.com',
      'http://example.com',
      'data:text/html,hello',
      '#section',
      '',
      '/BMAD-METHOD/page/',
      'relative/path',
      '/docs/guide/page.md',
      '/docs/guide/page.md#section',
      '/docs/guide/page.md?v=1',
      '/docs/index.md',
    ];

    for (const href of skipped) {
      const tree = makeAnchorTree(href);
      transformBase(tree, { base: BASE });
      assert.equal(getHref(tree), href);
    }

    const buttonTree = makeElementTree('button', { href: '/page/' });
    transformBase(buttonTree, { base: BASE });
    assert.equal(buttonTree.children[0].properties.href, '/page/');

    const imgDataTree = makeElementTree('img', { src: '/img/logo.png', 'data-url': '/some/path', srcset: '/img/logo-2x.png 2x' });
    transformBase(imgDataTree, { base: BASE });
    assert.equal(imgDataTree.children[0].properties['data-url'], '/some/path');
    assert.equal(imgDataTree.children[0].properties.srcset, '/img/logo-2x.png 2x');
  });

  it('rewrites raw HTML nodes in place without auto-closing partial tags or mutating comments', () => {
    const cases = [
      ['<img src="/img/logo.png">', BASE, '<img src="/BMAD-METHOD/img/logo.png">'],
      ["<img src='/img/logo.png'>", BASE, '<img src="/BMAD-METHOD/img/logo.png">'],
      ['<a href="/page/">link</a>', BASE, '<a href="/BMAD-METHOD/page/">link</a>'],
      ['<a href="/start/">Start</a>', BASE, '<a href="/BMAD-METHOD/start/">Start</a>'],
      ['<a href="/start/">', BASE, '<a href="/BMAD-METHOD/start/">'],
      ['<a href="/start/?a=1&amp;b=2">', BASE, '<a href="/BMAD-METHOD/start/?a=1&amp;b=2">'],
      ['<script src="/js/app.js"></script>', BASE, '<script src="/BMAD-METHOD/js/app.js"></script>'],
      ['<img src="//cdn.example.com/img.png">', BASE, '<img src="//cdn.example.com/img.png">'],
      ['<img src="/BMAD-METHOD/img/logo.png">', BASE, '<img src="/BMAD-METHOD/img/logo.png">'],
      ['<a href="/page/"><img src="/img/logo.png"></a>', BASE, '<a href="/BMAD-METHOD/page/"><img src="/BMAD-METHOD/img/logo.png"></a>'],
      ['<a href="https://example.com">external</a>', BASE, '<a href="https://example.com">external</a>'],
      ['<a href="/docs/guide/page.md">Guide</a>', BASE, '<a href="/BMAD-METHOD/guide/page/">Guide</a>'],
      ['<a href="/docs/guide/page.md#sec">Guide</a>', BASE, '<a href="/BMAD-METHOD/guide/page/#sec">Guide</a>'],
      ['<a href="/docs/guide/page.md">Guide</a>', '/', '<a href="/guide/page/">Guide</a>'],
      ['<!-- <img src="/img/logo.png"> -->', BASE, '<!-- <img src="/img/logo.png"> -->'],
      ['<div class="callout">', BASE, '<div class="callout">'],
      ['</div>', BASE, '</div>'],
      ['<img src="/img/logo.png">', '/', '<img src="/img/logo.png">'],
    ];

    for (const [raw, base, expected] of cases) {
      const tree = { type: 'root', children: [{ type: 'raw', value: raw }] };
      transformBase(tree, { base });
      assert.equal(getRawValue(tree), expected);
    }

    // Split inline HTML (`<a href="/start/">Start</a>` as separate raw/text/raw nodes)
    const splitTree = {
      type: 'root',
      children: [
        { type: 'raw', value: '<a href="/start/">' },
        { type: 'text', value: 'Start' },
        { type: 'raw', value: '</a>' },
      ],
    };
    transformBase(splitTree, { base: BASE });
    assert.deepEqual(
      splitTree.children.map((node) => node.value),
      ['<a href="/BMAD-METHOD/start/">', 'Start', '</a>'],
    );
  });

  it('composes cleanly with rehype-markdown-links without double-prefixing', () => {
    const mdTree = makeAnchorTree('./sibling.md');
    transform(mdTree, STD_FILE, { ...STD_OPTS, base: BASE });
    transformBase(mdTree, { base: BASE });
    assert.equal(getHref(mdTree), '/BMAD-METHOD/guide/sibling/');

    const extTree = makeAnchorTree('https://example.com');
    transform(extTree, STD_FILE, { ...STD_OPTS, base: BASE });
    transformBase(extTree, { base: BASE });
    assert.equal(getHref(extTree), 'https://example.com');

    const pageTree = makeAnchorTree('/page/');
    transform(pageTree, STD_FILE, { ...STD_OPTS, base: BASE });
    transformBase(pageTree, { base: BASE });
    assert.equal(getHref(pageTree), '/BMAD-METHOD/page/');
  });
});

describe('rehype-inline-diagrams', () => {
  it('inlines authored SVG diagrams, respects titles, and invalidates cache on mtime change', () => {
    const dRoot = makeDiagramFixture();
    const EN_PAGE = '/project/docs/build/a-change.md';

    try {
      const inlined = inlineDiagrams(makeImgTree('/diagrams/flow.svg'), EN_PAGE, dRoot);
      assert.equal(firstTag(inlined), 'svg');
      assert.equal(JSON.stringify(inlined).includes('"img"'), false);

      const raster = inlineDiagrams(makeImgTree('/diagrams/flow.png'), EN_PAGE, dRoot);
      assert.equal(firstTag(raster), 'img');
      const elsewhere = inlineDiagrams(makeImgTree('/img/flow.svg'), EN_PAGE, dRoot);
      assert.equal(firstTag(elsewhere), 'img');
      const missing = inlineDiagrams(makeImgTree('/diagrams/nope.svg'), EN_PAGE, dRoot);
      assert.equal(firstTag(missing), 'img');

      const english = inlineDiagrams(makeImgTree('/diagrams/flow.svg'), EN_PAGE, dRoot);
      assert.equal(textValues(english).includes('Start'), true);

      const labelled = inlineDiagrams(makeImgTree('/diagrams/flow.svg', 'the build run'), EN_PAGE, dRoot);
      assert.equal(labelled.children[0].properties.ariaLabel, 'the build run');

      writeDiagram(dRoot, 'titled', '<svg aria-labelledby="t" viewBox="0 0 10 10"><title id="t">Its own title</title></svg>');
      const titled = inlineDiagrams(makeImgTree('/diagrams/titled.svg', 'alt text'), EN_PAGE, dRoot);
      assert.equal(titled.children[0].properties.ariaLabel, undefined);

      // The dev server is one long-lived process: reuse one transform instance so
      // its internal mtime cache is genuinely exercised across disk updates.
      const sharedTransform = rehypeInlineDiagrams({ root: dRoot });
      const initialTree = makeImgTree('/diagrams/flow.svg');
      sharedTransform(initialTree, { path: EN_PAGE });
      assert.equal(textValues(initialTree).includes('Start'), true);

      writeDiagram(dRoot, 'flow', '<svg class="bmad-diagram" viewBox="0 0 10 10"><text>Redrawn</text></svg>');
      const future = Date.now() / 1000 + 10;
      utimesSync(join(dRoot, 'src', 'diagrams', 'flow.svg'), future, future);
      const rereadTree = makeImgTree('/diagrams/flow.svg');
      sharedTransform(rereadTree, { path: EN_PAGE });
      assert.equal(textValues(rereadTree).includes('Redrawn'), true);

      // Sidecar .txt injection for SVG diagrams
      writeFileSync(join(dRoot, 'src', 'diagrams', 'flow.txt'), 'Diagram: Flow\n\nStep 1 -> Step 2\n');
      const withSidecar = inlineDiagrams(makeImgTree('/diagrams/flow.svg'), EN_PAGE, dRoot);
      assert.equal(withSidecar.children[0].tagName, 'svg');
      assert.equal(withSidecar.children[0].properties.ariaDescribedBy, 'diagram-desc-flow');
      assert.equal(withSidecar.children[1]?.tagName, 'div');
      assert.equal(withSidecar.children[1]?.properties?.id, 'diagram-desc-flow');
      assert.equal(withSidecar.children[1]?.properties?.className?.includes('sr-only'), true);

      // Standalone image inside <p> upgrades <p> to <figure> to keep HTML5 valid
      const pTree = {
        type: 'root',
        children: [
          {
            type: 'element',
            tagName: 'p',
            properties: {},
            children: [{ type: 'element', tagName: 'img', properties: { src: '/diagrams/flow.svg', alt: 'flow' }, children: [] }],
          },
        ],
      };
      inlineDiagrams(pTree, EN_PAGE, dRoot);
      assert.equal(pTree.children[0].tagName, 'figure');
      assert.equal(pTree.children[0].properties.className?.includes('bmad-diagram-figure'), true);
      assert.equal(pTree.children[0].children[0].tagName, 'svg');
      assert.equal(pTree.children[0].children[1].tagName, 'div');

      // Linked image inside <p><a><img></a></p> uses <span> so HTML parsing never splits the link/paragraph
      const linkedInParagraphTree = {
        type: 'root',
        children: [
          {
            type: 'element',
            tagName: 'p',
            properties: {},
            children: [
              { type: 'text', value: 'See ' },
              {
                type: 'element',
                tagName: 'a',
                properties: { href: '/build/' },
                children: [{ type: 'element', tagName: 'img', properties: { src: '/diagrams/flow.svg', alt: 'flow' }, children: [] }],
              },
              { type: 'text', value: ' for details.' },
            ],
          },
        ],
      };
      inlineDiagrams(linkedInParagraphTree, EN_PAGE, dRoot);
      const paragraph = linkedInParagraphTree.children[0];
      assert.equal(paragraph.tagName, 'p');
      const link = paragraph.children[1];
      assert.equal(link.tagName, 'a');
      assert.equal(link.children[0].tagName, 'svg');
      assert.equal(link.children[1].tagName, 'span');
      assert.equal(link.children[1].properties.className?.includes('sr-only'), true);
      assert.equal(link.children[1].properties.id, 'diagram-desc-flow');

      // Edited .txt sidecar busts cache on next run of the shared transform
      const initialSidecarTree = makeImgTree('/diagrams/flow.svg');
      sharedTransform(initialSidecarTree, { path: EN_PAGE });
      assert.equal(textValues(initialSidecarTree).includes('Diagram: Flow'), true);

      writeFileSync(join(dRoot, 'src', 'diagrams', 'flow.txt'), 'Diagram: Flow Updated\n');
      const futureTxt = Date.now() / 1000 + 20;
      utimesSync(join(dRoot, 'src', 'diagrams', 'flow.txt'), futureTxt, futureTxt);
      const updatedSidecar = makeImgTree('/diagrams/flow.svg');
      sharedTransform(updatedSidecar, { path: EN_PAGE });
      assert.equal(textValues(updatedSidecar).includes('Diagram: Flow Updated'), true);

      // Informative raster image in public/img/ with matching .txt sidecar
      mkdirSync(join(dRoot, 'public', 'img'), { recursive: true });
      writeFileSync(join(dRoot, 'public', 'img', 'overview.txt'), 'Diagram: Overview raster\n');
      const rasterWithSidecar = inlineDiagrams(makeImgTree('/img/overview.png', 'overview'), EN_PAGE, dRoot);
      assert.equal(rasterWithSidecar.children[0].tagName, 'img');
      assert.equal(rasterWithSidecar.children[0].properties.ariaDescribedBy, 'diagram-desc-overview');
      assert.equal(rasterWithSidecar.children[1]?.properties?.id, 'diagram-desc-overview');
    } finally {
      rmSync(dRoot, { recursive: true, force: true });
    }
  });
});
