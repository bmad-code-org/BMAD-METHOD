/**
 * Site URL resolver regression tests.
 *
 * Usage: node --test docs-site/test/test-site-url.mjs
 */

import assert from 'node:assert/strict';
import { after, describe, it } from 'node:test';
import { getSiteUrl } from '../src/lib/site-url.mjs';

const originalSiteUrl = process.env.SITE_URL;
const originalRepository = process.env.GITHUB_REPOSITORY;

function setEnvironment(siteUrl, repository) {
  if (siteUrl === undefined) {
    delete process.env.SITE_URL;
  } else {
    process.env.SITE_URL = siteUrl;
  }

  if (repository === undefined) {
    delete process.env.GITHUB_REPOSITORY;
  } else {
    process.env.GITHUB_REPOSITORY = repository;
  }
}

describe('getSiteUrl', () => {
  after(() => {
    setEnvironment(originalSiteUrl, originalRepository);
  });

  it('removes a trailing slash from a root deployment URL', () => {
    setEnvironment('https://docs.example/', undefined);
    assert.equal(getSiteUrl(), 'https://docs.example');
  });

  it('removes repeated trailing slashes from a root deployment URL', () => {
    setEnvironment('https://docs.example////', undefined);
    assert.equal(getSiteUrl(), 'https://docs.example');
  });

  it('preserves a custom base path while removing trailing slashes', () => {
    setEnvironment('https://example.github.io/team/repo///', undefined);
    assert.equal(getSiteUrl(), 'https://example.github.io/team/repo');
  });

  it('leaves an already normalized override unchanged', () => {
    setEnvironment('https://docs.example', undefined);
    assert.equal(getSiteUrl(), 'https://docs.example');
  });

  it('prefers SITE_URL over the GitHub repository fallback', () => {
    setEnvironment('https://docs.example/', 'ignored/repository');
    assert.equal(getSiteUrl(), 'https://docs.example');
  });

  it('uses the GitHub Pages fallback when SITE_URL is empty', () => {
    setEnvironment('', 'owner/repository');
    assert.equal(getSiteUrl(), 'https://owner.github.io/repository');
  });

  it('uses the local development fallback when deployment variables are absent', () => {
    setEnvironment(undefined, undefined);
    assert.equal(getSiteUrl(), 'http://localhost:3000');
  });

  it('rejects a malformed GitHub repository fallback', () => {
    setEnvironment('', 'malformed');
    assert.throws(() => getSiteUrl(), /Invalid GITHUB_REPOSITORY format/);
  });
});
