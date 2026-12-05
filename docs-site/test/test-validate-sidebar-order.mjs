/**
 * Tests for the YAML-backed sidebar order validator.
 *
 * Usage: node --test docs-site/test/test-validate-sidebar-order.mjs
 */

import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, it } from 'node:test';
import sidebarValidator from '../scripts/validate-sidebar-order.js';

const { checkDirectory, extractSidebarOrder } = sidebarValidator;

function withTempDir(files, run) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bmad-sidebar-'));
  try {
    for (const [name, content] of Object.entries(files)) {
      fs.writeFileSync(path.join(dir, name), content, 'utf-8');
    }
    return run(dir);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

describe('extractSidebarOrder', () => {
  it('parses block and flow sidebar mappings', () => {
    assert.deepEqual(extractSidebarOrder('---\ntitle: Page\nsidebar:\n  order: 5\n---\n# Hi\n'), {
      hasSidebar: true,
      order: 5,
    });
    assert.deepEqual(extractSidebarOrder('---\ntitle: Page\nsidebar: { label: "Intro", order: 2 }\n---\n# Hi\n'), {
      hasSidebar: true,
      order: 2,
    });
  });

  it('handles UTF-8 BOM, inline comments, and quoted keys', () => {
    assert.deepEqual(extractSidebarOrder('\uFEFF---\ntitle: BOM\nsidebar: # comment\n  order: 3 # trailing comment\n---\n'), {
      hasSidebar: true,
      order: 3,
    });
    assert.deepEqual(extractSidebarOrder('---\n"sidebar":\n  "order": 4\n---\n'), {
      hasSidebar: true,
      order: 4,
    });
    assert.deepEqual(extractSidebarOrder("---\n'sidebar': { 'order': 6 }\n---\n"), {
      hasSidebar: true,
      order: 6,
    });
  });

  it('distinguishes negative, zero, float, and string orders as invalid-order (not missing-order)', () => {
    for (const rawOrder of ['-1', '0', '1.5', '"2"', 'abc']) {
      assert.deepEqual(extractSidebarOrder(`---\nsidebar:\n  order: ${rawOrder}\n---\n`), {
        hasSidebar: true,
        order: null,
        orderInvalid: true,
      });
    }
    assert.deepEqual(extractSidebarOrder('---\nsidebar: { order: -1 }\n---\n'), {
      hasSidebar: true,
      order: null,
      orderInvalid: true,
    });
  });

  it('reports missing-order when sidebar block omits a direct order field', () => {
    assert.deepEqual(extractSidebarOrder('---\nsidebar:\n  label: Only Label\n---\n'), {
      hasSidebar: true,
      order: null,
    });
    assert.deepEqual(extractSidebarOrder('---\nsidebar:\n  badge:\n    order: 5\n---\n'), {
      hasSidebar: true,
      order: null,
    });
    assert.deepEqual(extractSidebarOrder('---\nsidebar:\n---\n'), {
      hasSidebar: true,
      order: null,
    });
  });

  it('returns hasSidebar: false when frontmatter or sidebar is absent', () => {
    assert.deepEqual(extractSidebarOrder('# Just markdown\n'), { hasSidebar: false });
    assert.deepEqual(extractSidebarOrder('---\ntitle: No Sidebar\n---\n'), { hasSidebar: false });
  });

  it('surfaces malformed YAML frontmatter as a parseError instead of absent sidebar metadata', () => {
    const result = extractSidebarOrder('---\ntitle: [unfinished\nsidebar:\n  order: 1\n---\n');
    assert.equal(result.hasSidebar, false);
    assert.equal(typeof result.parseError, 'string');
    assert.ok(result.parseError.length > 0);
  });
});

describe('checkDirectory', () => {
  it('flags negative order as invalid-order alongside duplicates, gaps, and missing-order', () => {
    withTempDir(
      {
        'a.md': '---\nsidebar:\n  order: 1\n---\n',
        'b.md': '---\nsidebar:\n  order: 1\n---\n',
        'c.md': '---\nsidebar:\n  order: 3\n---\n',
        'd.md': '---\nsidebar: # comment\n  order: -1\n---\n',
        'e.md': '---\nsidebar:\n  label: Missing\n---\n',
        'f.md': '---\ntitle: [unfinished\nsidebar:\n  order: 2\n---\n',
      },
      (dir) => {
        const { issues } = checkDirectory(dir);
        const byType = Object.groupBy(issues, (issue) => issue.type);

        assert.equal(byType['invalid-frontmatter']?.length, 1);
        assert.equal(path.basename(byType['invalid-frontmatter'][0].file), 'f.md');
        assert.equal(byType['invalid-order']?.length, 1);
        assert.equal(path.basename(byType['invalid-order'][0].file), 'd.md');
        assert.equal(byType['missing-order']?.length, 1);
        assert.equal(path.basename(byType['missing-order'][0].file), 'e.md');
        assert.equal(byType['duplicate-order']?.length, 2);
        assert.equal(byType.gap?.length, 1);
        assert.equal(byType.gap[0].missing, 2);
      },
    );
  });
});
