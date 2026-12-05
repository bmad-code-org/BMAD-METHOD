// Discord notification formatting and webhook delivery helpers.
// Used by `.github/workflows/discord.yaml` via `actions/github-script@v8`.

const GRAPHEME_SEGMENTER = new Intl.Segmenter('en', { granularity: 'grapheme' });
const MARKDOWN_SPECIAL_RE = /[[\]\\*_()`~]/g;
const WRAPPED_URL_RE = /<https?:\/\/[^\s<>]+>/g;
const BARE_URL_RE = /https?:\/\/[^\s<>]+/g;
const TRAILING_URL_RE = /<?https?:\/\/\S*$/;

/**
 * Split text into user-perceived grapheme clusters so truncation never splits
 * multi-byte UTF-8 sequences or composite emoji.
 * @param {string} text
 * @returns {string[]}
 */
export function splitGraphemes(text) {
  return Array.from(GRAPHEME_SEGMENTER.segment(text), (seg) => seg.segment);
}

/**
 * Normalize line breaks to spaces and truncate to `maxLen` graphemes
 * (or 80 graphemes for wall-of-text runs with fewer than 3 spaces).
 * @param {string | null | undefined} input
 * @param {number} maxLen
 * @returns {{ text: string, truncated: boolean }}
 */
export function truncateText(input, maxLen) {
  const normalized = String(input ?? '').replaceAll(/[\r\n]/g, ' ');
  const graphemes = splitGraphemes(normalized);
  let slice = graphemes.slice(0, maxLen);
  let truncated = graphemes.length > maxLen;

  const spaces = slice.filter((g) => g === ' ').length;
  if (spaces < 3 && slice.length > 80) {
    slice = slice.slice(0, 80);
    truncated = true;
  }

  return { text: slice.join(''), truncated };
}

/**
 * Remove an incomplete URL fragment left at the end of truncated text.
 * @param {string} text
 * @returns {string}
 */
export function stripTrailingUrl(text) {
  return text.replace(TRAILING_URL_RE, '');
}

/**
 * Wrap bare http(s) URLs in `<...>` to suppress Discord auto-embeds.
 * @param {string} text
 * @returns {string}
 */
export function wrapUrls(text) {
  return text.replaceAll(BARE_URL_RE, (url, offset, full) => {
    const prev = offset > 0 ? full[offset - 1] : '';
    const next = full[offset + url.length] ?? '';
    if (prev === '<' && next === '>') {
      return url;
    }
    return `<${url}>`;
  });
}

/**
 * Escape Discord markdown characters while preserving `<https://...>` links intact.
 * Mention suppression is handled natively via `allowed_mentions: { parse: [] }`.
 * @param {string} text
 * @returns {string}
 */
export function escapeDiscordMarkdown(text) {
  const input = String(text ?? '');
  let out = '';
  let lastIndex = 0;
  for (const match of input.matchAll(WRAPPED_URL_RE)) {
    const start = match.index ?? 0;
    out += input.slice(lastIndex, start).replaceAll(MARKDOWN_SPECIAL_RE, '\\$&');
    out += match[0];
    lastIndex = start + match[0].length;
  }
  out += input.slice(lastIndex).replaceAll(MARKDOWN_SPECIAL_RE, '\\$&');
  return out;
}

/**
 * Format a title with grapheme-safe truncation and Discord markdown escaping.
 * @param {string | null | undefined} rawTitle
 * @param {number} maxTitle
 * @returns {string}
 */
export function formatTitle(rawTitle, maxTitle = 100) {
  const { text, truncated } = truncateText(rawTitle, maxTitle);
  const escaped = escapeDiscordMarkdown(text);
  return truncated ? `${escaped}...` : escaped;
}

/**
 * Format an optional body snippet with truncation, incomplete-URL stripping,
 * embed-suppressing URL wrapping, and Discord markdown escaping.
 * @param {string | null | undefined} rawBody
 * @param {number} maxBody
 * @returns {string}
 */
export function formatBody(rawBody, maxBody = 250) {
  if (!rawBody) {
    return '';
  }
  const { text, truncated } = truncateText(rawBody, maxBody);
  const cleaned = truncated ? stripTrailingUrl(text) : text;
  const escaped = escapeDiscordMarkdown(wrapUrls(cleaned));
  const suffix = truncated ? `${escaped}...` : escaped;
  return suffix ? ` · ${suffix}` : '';
}

/**
 * Build a Discord webhook payload with native mention suppression.
 * @param {string} content
 * @returns {{ content: string, allowed_mentions: { parse: string[] } }}
 */
export function buildWebhookPayload(content) {
  return {
    content,
    allowed_mentions: { parse: [] },
  };
}

/**
 * Build the Discord payload for a `pull_request` event.
 * @param {{ action: string, pull_request: { merged?: boolean, number: number, html_url: string, title: string, user: { login: string }, body?: string | null } }} event
 * @param {{ maxTitle?: number, maxBody?: number }} [limits]
 */
export function buildPullRequestPayload(event, { maxTitle = 100, maxBody = 250 } = {}) {
  const pr = event.pull_request;
  let icon = '❌';
  let label = 'Closed';
  if (event.action === 'opened') {
    icon = '🔀';
    label = 'New PR';
  } else if (event.action === 'closed' && pr.merged) {
    icon = '🎉';
    label = 'Merged';
  }
  const title = formatTitle(pr.title, maxTitle);
  const body = formatBody(pr.body, maxBody);
  const user = escapeDiscordMarkdown(pr.user?.login ?? 'unknown');
  const content = `${icon} **[${label} #${pr.number}: ${title}](<${pr.html_url}>)**\nby @${user}${body}`;
  return buildWebhookPayload(content);
}

/**
 * Build the Discord payload for an `issues` event.
 * @param {{ issue: { number: number, html_url: string, title: string, user: { login: string }, body?: string | null } }} event
 * @param {{ maxTitle?: number, maxBody?: number }} [limits]
 */
export function buildIssuePayload(event, { maxTitle = 100, maxBody = 250 } = {}) {
  const issue = event.issue;
  const title = formatTitle(issue.title, maxTitle);
  const body = formatBody(issue.body, maxBody);
  const user = escapeDiscordMarkdown(issue.user?.login ?? 'unknown');
  const content = `🐛 **[Issue #${issue.number}: ${title}](<${issue.html_url}>)**\nby @${user}${body}`;
  return buildWebhookPayload(content);
}

/**
 * Deliver a JSON payload to a Discord webhook URL with retries on failure.
 * @param {string | undefined} webhook
 * @param {object} payload
 * @param {{ retries?: number, retryDelayMs?: number, fetchImpl?: typeof fetch }} [options]
 */
export async function postDiscordWebhook(webhook, payload, { retries = 2, retryDelayMs = 1000, fetchImpl = fetch } = {}) {
  if (!webhook) {
    return { sent: false };
  }
  const serialized = JSON.stringify(payload);
  let lastError;
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    try {
      const response = await fetchImpl(webhook, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: serialized,
      });
      if (response.ok) {
        return { sent: true, status: response.status };
      }
      lastError = new Error(`Discord webhook returned HTTP ${response.status}`);
    } catch (error) {
      lastError = error;
    }
    if (attempt < retries && retryDelayMs > 0) {
      await new Promise((resolve) => setTimeout(resolve, retryDelayMs));
    }
  }
  throw lastError;
}

/**
 * Entrypoint called by `actions/github-script@v8` in `.github/workflows/discord.yaml`.
 * @param {{ eventName: string, payload: any }} context
 * @param {{ webhook?: string, maxTitle?: number, maxBody?: number }} options
 */
export async function notifyFromContext(context, { webhook, maxTitle = 100, maxBody = 250 } = {}) {
  if (!webhook) {
    return { sent: false };
  }
  let body;
  if (context.eventName === 'pull_request') {
    body = buildPullRequestPayload(context.payload, { maxTitle, maxBody });
  } else if (context.eventName === 'issues') {
    body = buildIssuePayload(context.payload, { maxTitle, maxBody });
  } else {
    throw new Error(`Unsupported event for Discord notification: ${context.eventName}`);
  }
  return postDiscordWebhook(webhook, body);
}
