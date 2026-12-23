"""Unit tests for `.github/scripts/discord-notify.mjs`."""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DISCORD_SCRIPT = REPO_ROOT / ".github" / "scripts" / "discord-notify.mjs"


def _run_node(js_body: str) -> dict:
    node = shutil.which("node")
    if node is None:
        raise unittest.SkipTest("node is not available on PATH")
    script_url = DISCORD_SCRIPT.resolve().as_uri()
    wrapper = f"""
import * as discord from {json.dumps(script_url)};
const result = await (async () => {{
{js_body}
}})();
process.stdout.write(JSON.stringify(result));
"""
    res = subprocess.run(
        [node, "--input-type=module", "-e", wrapper],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if res.returncode != 0:
        raise AssertionError(f"node exited {res.returncode}:\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}")
    return json.loads(res.stdout)


class DiscordNotifyTest(unittest.TestCase):
    def test_grapheme_safe_truncation_never_splits_multibyte_or_emoji(self):
        out = _run_node(
            r"""
            const family = '👨‍👩‍👧‍👦';
            const title = `${family} café 日本語 ${family} end`;
            return {
              t5: discord.truncateText(title, 5),
              t10: discord.truncateText(title, 10),
              wall: discord.truncateText('🚀'.repeat(95), 250),
            };
            """
        )
        self.assertEqual(out["t5"]["text"], "👨‍👩‍👧‍👦 caf")
        self.assertTrue(out["t5"]["truncated"])
        self.assertEqual(out["t10"]["text"], "👨‍👩‍👧‍👦 café 日本語")
        self.assertTrue(out["t10"]["truncated"])
        # Wall-of-text (<3 spaces, >80 graphemes) caps at 80 whole emoji, never broken UTF-16 surrogates.
        self.assertEqual(out["wall"]["text"], "🚀" * 80)
        self.assertTrue(out["wall"]["truncated"])

    def test_escape_preserves_urls_and_mentions_without_at_space_hack(self):
        out = _run_node(
            r"""
            return {
              escaped: discord.escapeDiscordMarkdown('Hi @everyone check *bold* [link] and <https://example.com/a_b_(1)>!'),
              wrapped: discord.wrapUrls('See https://example.com/a_b and <https://already.wrapped/x>'),
              stripped: discord.stripTrailingUrl('Look at https://example.com/cut-off'),
            };
            """
        )
        # @everyone is NOT mangled to '@ everyone'; native allowed_mentions handles mention suppression.
        self.assertEqual(
            out["escaped"],
            r"Hi @everyone check \*bold\* \[link\] and <https://example.com/a_b_(1)>!",
        )
        self.assertEqual(
            out["wrapped"],
            "See <https://example.com/a_b> and <https://already.wrapped/x>",
        )
        self.assertEqual(out["stripped"], "Look at ")

    def test_pull_request_and_issue_payloads_suppress_mentions(self):
        out = _run_node(
            r"""
            const prOpened = discord.buildPullRequestPayload({
              action: 'opened',
              pull_request: {
                merged: false,
                number: 42,
                html_url: 'https://github.com/org/repo/pull/42',
                title: 'feat: add *stars* and @here support',
                user: { login: 'dev_user' },
                body: 'Details at https://example.com/docs_v1\nSecond line',
              },
            });
            const prMerged = discord.buildPullRequestPayload({
              action: 'closed',
              pull_request: {
                merged: true,
                number: 43,
                html_url: 'https://github.com/org/repo/pull/43',
                title: 'ship it',
                user: { login: 'alice' },
                body: null,
              },
            });
            const prClosed = discord.buildPullRequestPayload({
              action: 'closed',
              pull_request: {
                merged: false,
                number: 44,
                html_url: 'https://github.com/org/repo/pull/44',
                title: 'close it',
                user: { login: 'bob' },
                body: '',
              },
            });
            const issue = discord.buildIssuePayload({
              issue: {
                number: 7,
                html_url: 'https://github.com/org/repo/issues/7',
                title: 'Bug with `code`',
                user: { login: 'carol_dev' },
                body: 'See https://example.com/very-long-url-' + 'x'.repeat(260),
              },
            }, { maxTitle: 100, maxBody: 250 });
            return { prOpened, prMerged, prClosed, issue };
            """
        )
        for key in ("prOpened", "prMerged", "prClosed", "issue"):
            self.assertEqual(out[key]["allowed_mentions"], {"parse": []})

        self.assertIn(
            r"🔀 **[New PR #42: feat: add \*stars\* and @here support](<https://github.com/org/repo/pull/42>)**",
            out["prOpened"]["content"],
        )
        self.assertIn(
            r"by @dev\_user · Details at <https://example.com/docs_v1> Second line", out["prOpened"]["content"]
        )
        self.assertTrue(out["prMerged"]["content"].startswith("🎉 **[Merged #43:"))
        self.assertTrue(out["prClosed"]["content"].startswith("❌ **[Closed #44:"))
        self.assertIn(
            r"🐛 **[Issue #7: Bug with \`code\`](<https://github.com/org/repo/issues/7>)**", out["issue"]["content"]
        )
        # Truncated trailing URL was stripped cleanly before appending '...'
        self.assertTrue(out["issue"]["content"].endswith(" · See ..."))

    def test_webhook_delivery_noop_and_retries(self):
        out = _run_node(
            r"""
            const noop = await discord.postDiscordWebhook('', { content: 'x', allowed_mentions: { parse: [] } });
            let attempts = 0;
            let capturedBody = null;
            const fakeFetch = async (_url, opts) => {
              attempts += 1;
              capturedBody = JSON.parse(opts.body);
              return attempts < 2 ? { ok: false, status: 503 } : { ok: true, status: 204 };
            };
            const retried = await discord.postDiscordWebhook(
              'https://discord.invalid/api/webhooks/1/2',
              discord.buildWebhookPayload('hello @everyone'),
              { retries: 2, retryDelayMs: 0, fetchImpl: fakeFetch },
            );
            return { noop, attempts, retried, capturedBody };
            """
        )
        self.assertEqual(out["noop"], {"sent": False})
        self.assertEqual(out["attempts"], 2)
        self.assertEqual(out["retried"], {"sent": True, "status": 204})
        self.assertEqual(out["capturedBody"], {"content": "hello @everyone", "allowed_mentions": {"parse": []}})

    def test_combining_marks_and_oversized_messages_respect_discord_2000_char_limit(self):
        out = _run_node(
            r"""
            const manyAccents = ('a' + '\u0301'.repeat(20) + ' ').repeat(100);
            const giantCluster = 'a b c x' + '\u0301'.repeat(2100);
            const pr1 = discord.buildPullRequestPayload({
              action: 'opened',
              pull_request: {
                merged: false,
                number: 101,
                html_url: 'https://github.com/org/repo/pull/101',
                title: 'Combining marks test',
                user: { login: 'tester' },
                body: manyAccents,
              },
            });
            const pr2 = discord.buildPullRequestPayload({
              action: 'opened',
              pull_request: {
                merged: false,
                number: 102,
                html_url: 'https://github.com/org/repo/pull/102',
                title: 'Giant cluster test',
                user: { login: 'tester' },
                body: giantCluster,
              },
            });
            const direct = discord.buildWebhookPayload('x'.repeat(2500));
            return {
              len1: pr1.content.length,
              ends1: pr1.content.endsWith('...'),
              len2: pr2.content.length,
              content2: pr2.content,
              directLen: direct.content.length,
              directEnds: direct.content.endsWith('...'),
            };
            """
        )
        self.assertLessEqual(out["len1"], 2000)
        self.assertTrue(out["ends1"])
        self.assertLessEqual(out["len2"], 2000)
        self.assertIn("a b c ", out["content2"])
        self.assertLessEqual(out["directLen"], 2000)
        self.assertTrue(out["directEnds"])

    def test_429_honors_retry_after_and_400_does_not_retry(self):
        out = _run_node(
            r"""
            const slept = [];
            let calls = 0;
            const fetch429 = async () => {
              calls += 1;
              if (calls === 1) {
                return { ok: false, status: 429, headers: new Headers({ 'Retry-After': '2.5' }) };
              }
              if (calls === 2) {
                return { ok: false, status: 429, headers: new Headers({ 'Retry-After': '120' }) };
              }
              return { ok: true, status: 204, headers: new Headers() };
            };
            const res = await discord.postDiscordWebhook(
              'https://discord.invalid/api/webhooks/1/2',
              discord.buildWebhookPayload('rate limited'),
              {
                retries: 2,
                retryDelayMs: 500,
                maxRetryDelayMs: 10000,
                fetchImpl: fetch429,
                sleepImpl: async (ms) => { slept.push(ms); },
              },
            );

            let badCalls = 0;
            let badError = null;
            try {
              await discord.postDiscordWebhook(
                'https://discord.invalid/api/webhooks/1/2',
                discord.buildWebhookPayload('bad request'),
                {
                  retries: 2,
                  fetchImpl: async () => {
                    badCalls += 1;
                    return { ok: false, status: 400, headers: new Headers() };
                  },
                  sleepImpl: async () => {},
                },
              );
            } catch (err) {
              badError = err.message;
            }
            return { calls, slept, res, badCalls, badError };
            """
        )
        self.assertEqual(out["calls"], 3)
        self.assertEqual(out["slept"], [2500, 10000])
        self.assertEqual(out["res"], {"sent": True, "status": 204})
        self.assertEqual(out["badCalls"], 1)
        self.assertIn("400", out["badError"])

    def test_label_pills_bot_filter_contributor_callouts_releases_and_discussions(self):
        out = _run_node(
            r"""
            const botPr = discord.buildPullRequestPayload({
              action: 'opened',
              repository: { name: 'BMAD-METHOD' },
              pull_request: {
                number: 500,
                html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/pull/500',
                title: 'chore(deps): bump actions',
                user: { login: 'dependabot[bot]' },
                labels: [],
                body: '',
              },
            });
            const labeledPr = discord.buildPullRequestPayload({
              action: 'closed',
              repository: { name: 'BMAD-METHOD' },
              pull_request: {
                merged: true,
                number: 501,
                html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/pull/501',
                title: 'feat: add eval check',
                user: { login: 'dev' },
                labels: [{ name: 'status:in-progress' }, { name: 'type:feature' }, { name: 'area:evals' }],
                body: 'Adds eval check',
              },
            });
            const ignoredLabel = discord.buildIssuePayload({
              action: 'labeled',
              repository: { name: 'BMAD-METHOD' },
              label: { name: 'status:confirmed' },
              issue: {
                number: 502,
                html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/issues/502',
                title: 'Some issue',
                user: { login: 'dev' },
                labels: [{ name: 'area:core' }],
                body: 'Details',
              },
            });
            const helpWanted = discord.buildIssuePayload({
              action: 'labeled',
              repository: { name: 'BMAD-METHOD' },
              label: { name: 'help wanted' },
              issue: {
                number: 502,
                html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/issues/502',
                title: 'Some issue',
                user: { login: 'dev' },
                labels: [{ name: 'area:core' }, { name: 'help wanted' }],
                body: 'Details',
              },
            });
            const calls = [];
            const fakeFetch = async (url, opts) => {
              calls.push({ url, body: JSON.parse(opts.body) });
              return { ok: true, status: 204 };
            };
            await discord.notifyFromContext(
              {
                eventName: 'release',
                payload: {
                  action: 'published',
                  repository: { name: 'BMAD-METHOD' },
                  release: {
                    draft: false,
                    prerelease: false,
                    tag_name: 'v7.3.0',
                    html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/releases/tag/v7.3.0',
                    body: 'Highlights here.',
                  },
                },
              },
              {
                webhook: 'https://discord.invalid/feed',
                releasesWebhook: 'https://discord.invalid/releases',
                releaseAlertsRoleId: '999',
                fetchImpl: fakeFetch,
              },
            );
            await discord.notifyFromContext(
              {
                eventName: 'discussion',
                payload: {
                  action: 'created',
                  repository: { name: 'BMAD-METHOD' },
                  discussion: {
                    number: 3398,
                    html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/discussions/3398',
                    title: 'Built with BMad',
                    category: { name: 'Show and tell' },
                    user: { login: 'maker' },
                    body: 'Project notes.',
                  },
                },
              },
              {
                webhook: 'https://discord.invalid/feed',
                showcaseWebhook: 'https://discord.invalid/showcase',
                fetchImpl: fakeFetch,
              },
            );
            return { botPr, labeledPr, ignoredLabel, helpWanted, calls };
            """
        )
        self.assertIsNone(out["botPr"])
        self.assertTrue(out["labeledPr"]["content"].startswith("🎉 `BMAD-METHOD` `area:evals` `type:feature`"))
        self.assertIsNone(out["ignoredLabel"])
        self.assertTrue(out["helpWanted"]["content"].startswith("🤝 `BMAD-METHOD` `area:core` `help wanted`"))
        self.assertEqual(len(out["calls"]), 2)
        self.assertEqual(out["calls"][0]["url"], "https://discord.invalid/releases")
        self.assertEqual(out["calls"][0]["body"]["allowed_mentions"], {"parse": [], "roles": ["999"]})
        self.assertIn("<@&999>", out["calls"][0]["body"]["content"])
        self.assertEqual(len(out["calls"][0]["body"]["embeds"]), 1)
        self.assertEqual(out["calls"][0]["body"]["embeds"][0]["description"], "Highlights here.")
        self.assertEqual(out["calls"][1]["url"], "https://discord.invalid/showcase")
        self.assertTrue(out["calls"][1]["body"]["content"].startswith("🔥 `BMAD-METHOD` **[Show and tell #3398:"))

    def test_release_cover_uses_only_the_published_comic_asset_in_the_existing_embed(self):
        out = _run_node(
            r"""
            const url = 'https://github.com/bmad-code-org/BMAD-METHOD/releases/download/v7.3.0/BMad-7.3-02-Comic.png';
            const cover = { name: 'BMad-7.3-02-Comic.png', content_type: 'image/png', browser_download_url: url };
            const release = { tag_name: 'v7.3.0', name: 'BMad Method v7.3.0', body: 'Approved text.' };
            const build = (assets) => discord.buildReleasePayload({ release: { ...release, assets } });
            const other = { ...cover, name: 'screenshot.png' };
            return {
              url, plain: build(), illustrated: build([other, cover]),
              unrelated: build([other, { ...cover, content_type: 'application/zip' }]),
            };
            """
        )
        plain = out["plain"]
        self.assertNotIn("image", plain["embeds"][0])
        self.assertEqual(out["unrelated"], plain)
        self.assertEqual(out["illustrated"]["embeds"][0].pop("image"), {"url": out["url"]})
        self.assertEqual(out["illustrated"], plain)

    def test_release_embed_formatting_title_dedup_and_clean_line_truncation(self):
        out = _run_node(
            r"""
            const full = discord.buildReleasePayload(
              {
                repository: { name: 'BMAD-METHOD' },
                release: {
                  draft: false,
                  prerelease: false,
                  tag_name: 'v7.2.1',
                  name: 'BMad Method v7.2.1',
                  html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/releases/tag/v7.2.1',
                  body: [
                    '## v7.2.1 - 2026-12-06',
                    '',
                    '**Short summary with `code`.**',
                    '',
                    '### 🐛 Fixes',
                    '',
                    '* **First fix.** Details ([#3406](https://github.com/bmad-code-org/BMAD-METHOD/pull/3406)).',
                    '  * Nested bullet.',
                    '#### Minor subheading',
                  ].join('\n'),
                },
              },
              { releaseAlertsRoleId: '12345' },
            );

            const prerelease = discord.buildReleasePayload(
              {
                repository: { name: 'BMAD-METHOD' },
                release: {
                  draft: false,
                  prerelease: true,
                  tag_name: 'v7.3.0-rc.1',
                  name: 'Release Candidate',
                  html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/releases/tag/v7.3.0-rc.1',
                  body: '',
                },
              },
              { releaseAlertsRoleId: '12345' },
            );

            const longBody = [
              '**Lead summary.**',
              '',
              '### ✨ Features',
              '',
              '- Feature one is great.',
              '- Feature two is also great.',
              '',
              '### 🐛 Fixes',
              '',
              '- Fix one is very long: ' + 'x'.repeat(200),
            ].join('\n');
            const trimmed = discord.buildReleasePayload(
              {
                repository: { name: 'BMAD-METHOD' },
                release: {
                  draft: false,
                  prerelease: false,
                  tag_name: 'v7.2.0',
                  name: 'v7.2.0',
                  html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/releases/tag/v7.2.0',
                  body: longBody,
                },
              },
              { maxDescription: 215 },
            );

            const draft = discord.buildReleasePayload({
              repository: { name: 'BMAD-METHOD' },
              release: { draft: true, tag_name: 'v7.2.1', html_url: 'https://example.com' },
            });

            const codeAndH4 = discord.formatReleaseNotes(
              [
                'Summary line.',
                '',
                '```bash',
                '# keep comment inside fence',
                '* keep star inside fence',
                'echo ' + 'a'.repeat(120),
                '```',
              ].join('\n'),
              { htmlUrl: 'https://example.com/r', maxChars: 155 },
            );

            const orphanH4 = discord.formatReleaseNotes(
              [
                'Lead paragraph.',
                '',
                '#### Subheading',
                '',
                'Very long detail ' + 'b'.repeat(150),
              ].join('\n'),
              { htmlUrl: 'https://example.com/r', maxChars: 95 },
            );

            return { full, prerelease, trimmed, draft, codeAndH4, orphanH4 };
            """
        )
        self.assertIsNone(out["draft"])
        self.assertIn("# keep comment inside fence", out["codeAndH4"])
        self.assertIn("* keep star inside fence", out["codeAndH4"])
        self.assertIn("\n```\n\n… [Read the full release notes on GitHub](https://example.com/r)", out["codeAndH4"])
        self.assertLessEqual(len(out["codeAndH4"]), 155)
        self.assertIn("Lead paragraph.", out["orphanH4"])
        self.assertNotIn("**Subheading**", out["orphanH4"])
        self.assertLessEqual(len(out["orphanH4"]), 95)
        full = out["full"]
        self.assertEqual(full["content"], "🚀 <@&12345> **BMad Method v7.2.1** is live!")
        self.assertEqual(full["allowed_mentions"], {"parse": [], "roles": ["12345"]})
        embed = full["embeds"][0]
        self.assertEqual(embed["title"], "BMad Method v7.2.1")
        self.assertNotIn("v7.2.1 (BMad Method", embed["title"])
        self.assertNotIn("## v7.2.1", embed["description"])
        self.assertIn("**Short summary with `code`.**", embed["description"])
        self.assertIn("### 🐛 Fixes", embed["description"])
        self.assertIn(
            "- **First fix.** Details ([#3406](https://github.com/bmad-code-org/BMAD-METHOD/pull/3406)).",
            embed["description"],
        )
        self.assertIn("  - Nested bullet.", embed["description"])
        self.assertIn("**Minor subheading**", embed["description"])
        self.assertNotIn("\\*\\*", embed["description"])

        pre = out["prerelease"]
        self.assertEqual(pre["allowed_mentions"], {"parse": []})
        self.assertNotIn("<@&12345>", pre["content"])
        self.assertIn("`prerelease`", pre["content"])
        self.assertEqual(pre["embeds"][0]["title"], "BMAD-METHOD v7.3.0-rc.1 — Release Candidate")
        self.assertIn("View release notes on GitHub", pre["embeds"][0]["description"])

        trimmed_desc = out["trimmed"]["embeds"][0]["description"]
        self.assertLessEqual(len(trimmed_desc), 215)
        self.assertIn("- Feature two is also great.", trimmed_desc)
        self.assertNotIn("### 🐛 Fixes", trimmed_desc)
        self.assertTrue(
            trimmed_desc.endswith(
                "… [Read the full release notes on GitHub](https://github.com/bmad-code-org/BMAD-METHOD/releases/tag/v7.2.0)"
            )
        )

    def test_issue_form_area_label_extractor(self):
        labeler_url = (REPO_ROOT / ".github" / "scripts" / "issue-labeler.mjs").resolve().as_uri()
        out = _run_node(
            f"""
            const labeler = await import({json.dumps(labeler_url)});
            return {{
              valid: labeler.extractAreaLabel('### Module or Area\\n\\nToolsmith - Smithy (area:toolsmith)\\n\\n### Description'),
              other: labeler.extractAreaLabel('### Module or Area\\n\\nNot sure / Other'),
              injected: labeler.extractAreaLabel('### Module or Area\\n\\nFake (area:admin-hack)'),
              empty: labeler.extractAreaLabel(''),
              editedSwap: labeler.computeAreaLabelChanges({{
                action: 'edited',
                previousBody: '### Module or Area\\n\\nCore Tools (area:core)',
                body: '### Module or Area\\n\\nPlanning (area:planning)',
                existingLabels: [{{ name: 'area:core' }}, {{ name: 'area:docs' }}],
              }}),
              editedToOther: labeler.computeAreaLabelChanges({{
                action: 'edited',
                previousBody: '### Module or Area\\n\\nCore Tools (area:core)',
                body: '### Module or Area\\n\\nNot sure / Other',
                existingLabels: [{{ name: 'area:core' }}, {{ name: 'area:docs' }}],
              }}),
              editedUnchanged: labeler.computeAreaLabelChanges({{
                action: 'edited',
                previousBody: '### Module or Area\\n\\nCore Tools (area:core)',
                body: '### Module or Area\\n\\nCore Tools (area:core)\\n\\nEdited typo',
                existingLabels: [{{ name: 'area:core' }}, {{ name: 'area:docs' }}],
              }}),
            }};
            """
        )
        self.assertEqual(out["valid"], "area:toolsmith")
        self.assertIsNone(out["other"])
        self.assertIsNone(out["injected"])
        self.assertIsNone(out["empty"])
        self.assertEqual(out["editedSwap"], {"toAdd": ["area:planning"], "toRemove": ["area:core"]})
        self.assertEqual(out["editedToOther"], {"toAdd": [], "toRemove": ["area:core"]})
        self.assertEqual(out["editedUnchanged"], {"toAdd": [], "toRemove": []})

    def test_opened_issue_extracts_form_area_filters_bots_wraps_md_links_and_supports_pr_target(self):
        out = _run_node(
            r"""
            const openedIssue = discord.buildIssuePayload({
              action: 'opened',
              repository: { name: 'BMAD-METHOD' },
              issue: {
                number: 700,
                html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/issues/700',
                title: 'Bug in core',
                user: { login: 'reporter' },
                labels: [{ name: 'type:bug' }, { name: 'status:needs-triage' }],
                body: '### Module or Area\n\nCore Tools & BMad Agent (area:core)\n\nSee [guide](https://example.com/guide)',
              },
            });
            const botIssue = discord.buildIssuePayload({
              action: 'opened',
              repository: { name: 'BMAD-METHOD' },
              issue: {
                number: 701,
                html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/issues/701',
                title: 'Auto issue',
                user: { login: 'github-actions[bot]' },
                labels: [],
                body: 'Auto',
              },
            });
            const wrappedMd = discord.wrapUrls(
              'See [guide](https://example.com/guide), [wiki](https://en.wikipedia.org/wiki/Foo_(bar)), (https://example.com/docs), [https://example.com/ref], and https://example.com/search?q=foo)bar.',
            );
            const calls = [];
            await discord.notifyFromContext(
              {
                eventName: 'pull_request_target',
                payload: {
                  action: 'opened',
                  repository: { name: 'BMAD-METHOD' },
                  pull_request: {
                    merged: false,
                    number: 702,
                    html_url: 'https://github.com/bmad-code-org/BMAD-METHOD/pull/702',
                    title: 'fix: fork PR',
                    user: { login: 'forker' },
                    labels: [],
                    body: 'External PR',
                  },
                },
              },
              {
                webhook: 'https://discord.invalid/feed',
                fetchImpl: async (url, opts) => {
                  calls.push({ url, body: JSON.parse(opts.body) });
                  return { ok: true, status: 204 };
                },
              },
            );
            return { openedIssue, botIssue, wrappedMd, calls };
            """
        )
        self.assertTrue(
            out["openedIssue"]["content"].startswith("🐛 `BMAD-METHOD` `area:core` `type:bug` **[Issue #700:")
        )
        self.assertIn("<https://example.com/guide>\\)", out["openedIssue"]["content"])
        self.assertIsNone(out["botIssue"])
        self.assertEqual(
            out["wrappedMd"],
            "See [guide](<https://example.com/guide>), [wiki](<https://en.wikipedia.org/wiki/Foo_(bar)>), (<https://example.com/docs>), [<https://example.com/ref>], and <https://example.com/search?q=foo)bar.>",
        )
        self.assertEqual(len(out["calls"]), 1)
        self.assertTrue(out["calls"][0]["body"]["content"].startswith("🔀 `BMAD-METHOD` **[New PR #702:"))


if __name__ == "__main__":
    unittest.main()
