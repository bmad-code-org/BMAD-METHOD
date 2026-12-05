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


if __name__ == "__main__":
    unittest.main()
