/**
 * Redirect validator.
 *
 * Imports the shared redirect map from `src/redirects.mjs` and checks each entry
 * against the source docs and the built site:
 *   - the target must exist as a built page
 *   - the target must not itself be a redirect
 *   - the source must not still exist as a doc file
 *
 * Supports both string targets (`'start/install-bmad/'`) and Astro redirect
 * objects (`{ status: 301, destination: 'start/install-bmad/' }`).
 *
 * Runs as part of the docs build. Standalone usage after a build:
 *   node docs-site/scripts/validate-redirects.mjs
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { REDIRECTS } from '../src/redirects.mjs';

/**
 * Normalize a redirect map into `{ from, to }` entries.
 * Supports string targets and Astro `{ status, destination }` redirect objects.
 *
 * @param {Record<string, string | { status?: number, destination: string }>} redirectMap
 * @returns {{ from: string, to: string }[]} Entries; `to` is relative to the site base.
 */
export function normalizeRedirects(redirectMap) {
  if (!redirectMap || typeof redirectMap !== 'object' || Array.isArray(redirectMap)) {
    throw new Error('Redirects map must be a plain object');
  }

  const entries = [];
  for (const [from, target] of Object.entries(redirectMap)) {
    if (!from.startsWith('/')) {
      throw new Error(`Invalid redirect source "${from}": must start with "/"`);
    }

    let destination;
    if (typeof target === 'string') {
      destination = target;
    } else if (target && typeof target === 'object' && !Array.isArray(target) && typeof target.destination === 'string') {
      if (target.status !== undefined && (typeof target.status !== 'number' || !Number.isSafeInteger(target.status))) {
        throw new Error(`Invalid redirect status for "${from}": must be an integer`);
      }
      destination = target.destination;
    } else {
      throw new Error(`Invalid redirect target for "${from}": expected a string or { status, destination } object`);
    }

    const normalizedTo = destination.replace(/^\//, '');
    if (!normalizedTo) {
      throw new Error(`Invalid redirect destination for "${from}": must not be empty`);
    }

    entries.push({ from, to: normalizedTo });
  }
  return entries;
}

/**
 * Check redirect entries against the docs source tree and the built site.
 *
 * @param {{ from: string, to: string }[] | Record<string, string | { status?: number, destination: string }>} redirects
 * @param {{ docsDir: string, siteDir: string }} dirs
 * @returns {string[]} One message per problem; empty when all entries are valid.
 */
export function findRedirectProblems(redirects, { docsDir, siteDir }) {
  const entries = Array.isArray(redirects) ? redirects : normalizeRedirects(redirects);
  const problems = [];

  for (const { from, to } of entries) {
    const sourceBase = path.join(docsDir, from);
    if (fs.existsSync(`${sourceBase}.md`) || fs.existsSync(path.join(sourceBase, 'index.md'))) {
      problems.push(`${from} -> ${to}: source still exists as a doc page`);
    }

    const targetPage = path.join(siteDir, to, 'index.html');
    if (!fs.existsSync(targetPage)) {
      problems.push(`${from} -> ${to}: target was not built`);
    } else if (fs.readFileSync(targetPage, 'utf-8').includes('http-equiv="refresh"')) {
      problems.push(`${from} -> ${to}: target is itself a redirect`);
    }
  }

  return problems;
}

/**
 * Validate a redirect map against docs source and built site output.
 * Throws with every problem listed.
 *
 * @param {{ docsDir: string, siteDir: string }} dirs
 * @param {Record<string, string | { status?: number, destination: string }>} [redirectMap]
 * @returns {number} Number of redirects checked.
 */
export function validateRedirects(dirs, redirectMap = REDIRECTS) {
  const entries = normalizeRedirects(redirectMap);
  const problems = findRedirectProblems(entries, dirs);
  if (problems.length > 0) {
    throw new Error(`Invalid redirects:\n  ${problems.join('\n  ')}`);
  }
  return entries.length;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const siteRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const projectRoot = path.resolve(siteRoot, '..');
  try {
    const count = validateRedirects({
      docsDir: path.join(projectRoot, 'docs'),
      siteDir: path.join(siteRoot, 'dist'),
    });
    console.log(`All ${count} redirects valid.`);
  } catch (error) {
    console.error(error.message);
    process.exit(1);
  }
}
