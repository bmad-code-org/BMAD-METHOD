/**
 * Export standalone copies of the authored diagrams for the repo READMEs.
 *
 * The diagrams in `src/diagrams` carry no colours of their own: they name
 * tokens (`var(--dg-ink)`) and classes (`.node`, `.edge`) that `custom.css`
 * resolves per theme once the docs site inlines them. That is what lets one
 * drawing serve light and dark, but it also means the file is unreadable on
 * its own — a README loads it as an `<img>`, where no page CSS can reach it.
 *
 * So the README gets an export, not the source: the same geometry with every
 * token substituted for a literal colour and a ground painted behind it. The
 * dark ramp rather than the light one because a README is rendered on whichever
 * background the reader's GitHub theme picks, and only a drawing carrying its
 * own ground is legible on both. Literals rather than custom properties because
 * an export has to survive renderers thinner than a browser - resvg, which
 * powers most SVG-to-raster pipelines, drops `var()` and paints the fallback
 * black.
 *
 * Run `npm run export-readme-diagrams` after changing a source diagram.
 *
 * The README embeds a 2x PNG of the export rather than the SVG itself, so that
 * the overview and the banner ship the same way. Re-render it with headless
 * Chrome from the repo root (an HTML wrapper keeps the ground behind the image):
 *
 *   printf '<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#111418}img{display:block}</style><img src="docs/images/bmad-delivery-loop.svg" width="1120" height="490">' > .tmp-diagram.html
 *   "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --hide-scrollbars \
 *     --force-device-scale-factor=2 --window-size=1120,490 \
 *     --screenshot="$PWD/docs/images/bmad-delivery-loop.png" "file://$PWD/.tmp-diagram.html" && rm .tmp-diagram.html
 */

import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { fromHtml } from 'hast-util-from-html';
import { toHtml } from 'hast-util-to-html';
import { visit } from 'unist-util-visit';

const SITE_ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const REPO_ROOT = join(SITE_ROOT, '..');

/** Which diagram lands where. */
const EXPORTS = [{ diagram: 'bmad-delivery-loop', out: 'docs/images/bmad-delivery-loop.svg' }];

/**
 * The dark ramp, resolved. These are the values `custom.css` gives the
 * `--dg-*` tokens under `:root[data-theme='dark']`; keep the two in step.
 */
const RAMP = {
  surface: '#1a1e24',
  line: '#404854',
  ink: '#e6eaf0',
  muted: '#8c96a3',
  edge: '#8c96a3',
  ground: '#111418',
  accent: '#7fa0ff',
  ok: '#6fcf97',
  'ok-tint': 'rgba(111, 207, 151, 0.1)',
  warn: '#e0b25f',
  'warn-tint': 'rgba(224, 178, 95, 0.1)',
};

const SANS = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif";
const MONO = 'ui-monospace, SFMono-Regular, Menlo, monospace';

/** The class vocabulary from `custom.css`, with the ramp already substituted. */
const STYLE = `
  .bmad-diagram { font-family: ${SANS}; }
  .bmad-diagram text { fill: ${RAMP.ink}; }
  .bmad-diagram .node { fill: ${RAMP.surface}; stroke: ${RAMP.line}; stroke-width: 1; }
  .bmad-diagram .node.hot { stroke: ${RAMP.accent}; }
  .bmad-diagram .gate { fill: ${RAMP.ground}; stroke: ${RAMP.accent}; stroke-width: 1.5; }
  .bmad-diagram .chip { fill: ${RAMP.surface}; stroke: ${RAMP.line}; stroke-width: 1; }
  .bmad-diagram .chip.ok { fill: ${RAMP['ok-tint']}; stroke: ${RAMP.ok}; }
  .bmad-diagram .chip.warn { fill: ${RAMP['warn-tint']}; stroke: ${RAMP.warn}; }
  .bmad-diagram .band { fill: ${RAMP.surface}; stroke: ${RAMP.line}; stroke-opacity: 0.28; stroke-width: 1; }
  .bmad-diagram .panel { fill: none; stroke: ${RAMP.line}; stroke-width: 1; stroke-dasharray: 4 4; }
  .bmad-diagram .panel-title { fill: ${RAMP.accent}; }
  .bmad-diagram .slogan {
    font-family: ${MONO};
    font-size: 16px;
    letter-spacing: 0.085em;
    text-transform: uppercase;
    fill: ${RAMP.accent};
  }
  .bmad-diagram .slogan.alt { fill: ${RAMP.muted}; }
  .bmad-diagram .grid { fill: none; stroke: ${RAMP.line}; stroke-opacity: 0.22; stroke-width: 1; }
  .bmad-diagram .rule { fill: none; stroke: ${RAMP.line}; stroke-width: 1; }
  .bmad-diagram .edge { fill: none; stroke: ${RAMP.edge}; stroke-width: 1.5; }
  .bmad-diagram .edge.soft { stroke-width: 1.25; stroke-dasharray: 4 4; opacity: 0.85; }
  .bmad-diagram .edge.lens { opacity: 0.5; }
  .bmad-diagram .edge.entry { stroke: ${RAMP.accent}; }
  .bmad-diagram .head { fill: ${RAMP.edge}; }
  .bmad-diagram .head.accent { fill: ${RAMP.accent}; }
  .bmad-diagram .glyph { fill: ${RAMP.muted}; }
  .bmad-diagram .glyph .fold { fill: ${RAMP.ground}; opacity: 0.5; }
  .bmad-diagram .n { font-size: 14px; font-weight: 500; letter-spacing: -0.012em; text-anchor: middle; }
  .bmad-diagram .n.small { font-size: 12.5px; font-weight: 600; text-anchor: start; }
  .bmad-diagram .sub { font-size: 11.5px; fill: ${RAMP.muted}; }
  .bmad-diagram .sub.mid { text-anchor: middle; }
  .bmad-diagram .mono { font-family: ${MONO}; }
  .bmad-diagram .k {
    font-family: ${MONO};
    font-size: 10px;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    fill: ${RAMP.muted};
  }
`;

/**
 * Carry the class vocabulary in, resolve design tokens, and paint a ground behind
 * the drawing using HAST in SVG space so camelCase SVG attributes are preserved.
 *
 * The ground is one flat fill. A gradient was tried here and read as an effect
 * rather than a surface; the drawing's colour is the accent on the entry drops,
 * and it says more with nothing competing behind it.
 */
export function standalone(svg) {
  const tree = fromHtml(svg, { fragment: true, space: 'svg' });
  const rootSvg = tree.children.find((child) => child.type === 'element' && child.tagName === 'svg');
  if (!rootSvg) throw new Error('diagram has no root <svg> element');

  const width = rootSvg.properties?.width;
  const height = rootSvg.properties?.height;
  if (!width || !height) throw new Error('diagram has no intrinsic width and height');

  resolveTreeTokens(tree);

  const styleNode = {
    type: 'element',
    tagName: 'style',
    properties: {},
    children: [{ type: 'text', value: `${STYLE}  ` }],
  };
  const groundNode = {
    type: 'element',
    tagName: 'rect',
    properties: {
      width: String(width),
      height: String(height),
      rx: '20',
      fill: RAMP.ground,
    },
    children: [],
  };

  rootSvg.children.unshift({ type: 'text', value: '\n  ' }, styleNode, { type: 'text', value: '\n  ' }, groundNode);

  return toHtml(tree, { space: 'svg', closeEmptyElements: true });
}

/** Resolve every `var(--dg-*)` token inside element attributes and `<style>` blocks. */
function resolveTreeTokens(tree) {
  visit(tree, 'element', (node) => {
    if (node.properties) {
      for (const [key, value] of Object.entries(node.properties)) {
        if (typeof value === 'string' && value.includes('var(--dg-')) {
          node.properties[key] = resolveTokens(value);
        }
      }
    }

    if (node.tagName === 'style') {
      for (const child of node.children) {
        if (child.type === 'text' && child.value.includes('var(--dg-')) {
          child.value = resolveTokens(child.value);
        }
      }
    }
  });
}

/** Substitute every `var(--dg-*)` token in a string for its literal colour. */
export function resolveTokens(value) {
  return value.replaceAll(/var\(--dg-([\w-]+)\)/g, (whole, token) => {
    const colour = RAMP[token];
    if (!colour) throw new Error(`diagram names an unknown token: --dg-${token}`);
    return colour;
  });
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  for (const { diagram, out } of EXPORTS) {
    const source = join(SITE_ROOT, 'src', 'diagrams', `${diagram}.svg`);
    const svg = standalone(readFileSync(source, 'utf8'));
    const target = join(REPO_ROOT, out);
    writeFileSync(target, svg);
    console.log(`wrote ${out}`);

    const sidecarSource = join(SITE_ROOT, 'src', 'diagrams', `${diagram}.txt`);
    if (existsSync(sidecarSource)) {
      const sidecarOut = out.replace(/\.svg$/i, '.txt');
      writeFileSync(join(REPO_ROOT, sidecarOut), readFileSync(sidecarSource, 'utf8'));
      console.log(`wrote ${sidecarOut}`);
    }
  }
}
