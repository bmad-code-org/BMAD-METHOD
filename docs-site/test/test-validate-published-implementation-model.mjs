/**
 * Tests for validatePublishedImplementationModel.
 *
 * Usage: node --test docs-site/test/test-validate-published-implementation-model.mjs
 */

import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, it } from 'node:test';
import { validatePublishedImplementationModel } from '../scripts/validate-published-implementation-model.mjs';

function makeSiteDir() {
  return fs.mkdtempSync(path.join(os.tmpdir(), 'bmad-site-'));
}

describe('validatePublishedImplementationModel', () => {
  it('succeeds on a clean site directory with HTML only (including /bmad-agent-dev auto and agent_dev auto)', () => {
    const siteDir = makeSiteDir();
    try {
      fs.writeFileSync(
        path.join(siteDir, 'index.html'),
        '<html><body><p>Build a Change</p><pre>/bmad-agent-dev auto ticket 2.3</pre><code>agent_dev auto</code></body></html>\n',
      );
      validatePublishedImplementationModel(siteDir);
    } finally {
      fs.rmSync(siteDir, { recursive: true, force: true });
    }
  });

  it('throws with file:line when HTML contains an obsolete implementation term (including Dev-Auto / Dev Auto)', () => {
    const siteDir = makeSiteDir();
    try {
      fs.writeFileSync(path.join(siteDir, 'index.html'), '<html><body><p>Quick Dev is gone</p></body></html>\n');
      assert.throws(
        () => validatePublishedImplementationModel(siteDir),
        (error) => {
          assert.match(error.message, /index\.html:1: Quick Dev/);
          return true;
        },
      );

      fs.writeFileSync(path.join(siteDir, 'index.html'), '<html><body><p>Use Dev-Auto or Dev Auto</p></body></html>\n');
      assert.throws(
        () => validatePublishedImplementationModel(siteDir),
        (error) => {
          assert.match(error.message, /index\.html:1: Dev-Auto/);
          assert.match(error.message, /index\.html:1: Dev Auto/);
          return true;
        },
      );
    } finally {
      fs.rmSync(siteDir, { recursive: true, force: true });
    }
  });

  it('lets the v6 upgrade page name retired v6 skills in HTML and its Markdown twin', () => {
    const siteDir = makeSiteDir();
    try {
      const page = path.join(siteDir, 'start', 'upgrade-from-v6');
      fs.mkdirSync(page, { recursive: true });
      fs.writeFileSync(path.join(page, 'index.html'), '<html><body><p>bmad-quick-dev is now bmad-agent-dev</p></body></html>\n');
      fs.writeFileSync(path.join(siteDir, 'start', 'upgrade-from-v6.md'), '# Upgrade\n\nbmad-quick-dev is now bmad-agent-dev\n');
      validatePublishedImplementationModel(siteDir);
    } finally {
      fs.rmSync(siteDir, { recursive: true, force: true });
    }
  });

  it('scans nested subdirectories recursively across HTML and Markdown twins', () => {
    const siteDir = makeSiteDir();
    try {
      const nested = path.join(siteDir, 'guide', 'deep');
      fs.mkdirSync(nested, { recursive: true });
      fs.writeFileSync(path.join(nested, 'index.html'), '<html>\n<body>bmad-dev-auto</body>\n</html>\n');
      assert.throws(
        () => validatePublishedImplementationModel(siteDir),
        (error) => {
          assert.match(error.message, /guide[\\/]deep[\\/]index\.html:2: bmad-dev-auto/);
          return true;
        },
      );

      fs.rmSync(path.join(nested, 'index.html'));
      fs.writeFileSync(path.join(nested, 'page.md'), '# Guide\n\nLegacy quick-flow note\n');
      assert.throws(
        () => validatePublishedImplementationModel(siteDir),
        (error) => {
          assert.match(error.message, /guide[\\/]deep[\\/]page\.md:3: quick-flow/);
          return true;
        },
      );

      fs.writeFileSync(path.join(nested, 'page.md'), '# Guide\n\nLegacy bmad-qa-generate-e2e-tests note\n');
      assert.throws(
        () => validatePublishedImplementationModel(siteDir),
        (error) => {
          assert.match(error.message, /guide[\\/]deep[\\/]page\.md:3: bmad-qa-generate-e2e-tests/);
          return true;
        },
      );
    } finally {
      fs.rmSync(siteDir, { recursive: true, force: true });
    }
  });
});
