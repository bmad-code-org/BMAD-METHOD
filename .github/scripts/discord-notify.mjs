// Discord notification formatting and webhook delivery helpers.
// Used by `.github/workflows/discord.yaml` via `actions/github-script@v8`.

export const DISCORD_MAX_CONTENT = 2000;
const MAX_RETRY_AFTER_MS = 30_000;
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
 * Truncate `text` to at most `maxChars` UTF-16 code units without splitting a
 * grapheme cluster. Optionally appends `suffix` (within `maxChars`) when truncated.
 * @param {string} text
 * @param {number} maxChars
 * @param {string} [suffix]
 * @returns {{ text: string, truncated: boolean }}
 */
export function clampToCharBudget(text, maxChars, suffix = '') {
  if (maxChars <= 0) {
    return { text: '', truncated: text.length > 0 };
  }
  if (text.length <= maxChars) {
    return { text, truncated: false };
  }
  const effectiveSuffix = suffix.length <= maxChars ? suffix : '';
  const budget = maxChars - effectiveSuffix.length;
  const kept = [];
  let charCount = 0;
  for (const grapheme of splitGraphemes(text)) {
    if (charCount + grapheme.length > budget) {
      break;
    }
    kept.push(grapheme);
    charCount += grapheme.length;
  }
  // Avoid leaving an odd number of trailing backslashes from markdown escaping.
  let out = kept.join('');
  while (out.endsWith('\\')) {
    let trailingSlashes = 0;
    for (let i = out.length - 1; i >= 0 && out[i] === '\\'; i -= 1) {
      trailingSlashes += 1;
    }
    if (trailingSlashes % 2 === 1) {
      out = out.slice(0, -1);
    } else {
      break;
    }
  }
  return { text: `${out}${effectiveSuffix}`, truncated: true };
}

/**
 * Normalize line breaks to spaces and truncate to `maxLen` graphemes
 * (or 80 graphemes for wall-of-text runs with fewer than 3 spaces) while
 * also enforcing `maxChars` UTF-16 code units so combining-mark sequences
 * cannot exceed Discord's message limit.
 * @param {string | null | undefined} input
 * @param {number} maxLen
 * @param {number} [maxChars]
 * @returns {{ text: string, truncated: boolean }}
 */
export function truncateText(input, maxLen, maxChars = DISCORD_MAX_CONTENT) {
  const normalized = String(input ?? '').replaceAll(/[\r\n]/g, ' ');
  const graphemes = splitGraphemes(normalized);

  const kept = [];
  let charCount = 0;
  let truncated = false;
  for (const grapheme of graphemes) {
    if (kept.length >= maxLen || charCount + grapheme.length > maxChars) {
      truncated = true;
      break;
    }
    kept.push(grapheme);
    charCount += grapheme.length;
  }

  const spaces = kept.filter((g) => g === ' ').length;
  if (spaces < 3 && kept.length > 80) {
    kept.length = 80;
    truncated = true;
  }

  return { text: kept.join(''), truncated };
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
 * @param {number} [maxTitle]
 * @param {number} [maxChars]
 * @returns {string}
 */
export function formatTitle(rawTitle, maxTitle = 100, maxChars = DISCORD_MAX_CONTENT) {
  const { text, truncated } = truncateText(rawTitle, maxTitle, maxChars);
  const escaped = escapeDiscordMarkdown(text);
  const candidate = truncated ? `${escaped}...` : escaped;
  return clampToCharBudget(candidate, maxChars, '...').text;
}

/**
 * Format an optional body snippet with truncation, incomplete-URL stripping,
 * embed-suppressing URL wrapping, and Discord markdown escaping.
 * @param {string | null | undefined} rawBody
 * @param {number} [maxBody]
 * @param {number} [maxChars]
 * @returns {string}
 */
export function formatBody(rawBody, maxBody = 250, maxChars = DISCORD_MAX_CONTENT) {
  if (!rawBody || maxChars <= 3) {
    return '';
  }
  const prefix = ' · ';
  const innerBudget = maxChars - prefix.length;
  const { text, truncated } = truncateText(rawBody, maxBody, innerBudget);
  const cleaned = truncated ? stripTrailingUrl(text) : text;
  const escaped = escapeDiscordMarkdown(wrapUrls(cleaned));
  const candidate = truncated ? `${escaped}...` : escaped;
  const clamped = clampToCharBudget(candidate, innerBudget, '...').text;
  return clamped ? `${prefix}${clamped}` : '';
}

/**
 * Build a Discord webhook payload with native mention suppression and a hard
 * 2,000-character content cap (grapheme-safe).
 * @param {string} content
 * @returns {{ content: string, allowed_mentions: { parse: string[] } }}
 */
export function buildWebhookPayload(content) {
  const { text } = clampToCharBudget(String(content ?? ''), DISCORD_MAX_CONTENT, '...');
  return {
    content: text,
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
  const user = escapeDiscordMarkdown(pr.user?.login ?? 'unknown');
  const titleBudget = Math.max(0, DISCORD_MAX_CONTENT - `${icon} **[${label} #${pr.number}: ](<${pr.html_url}>)**\nby @${user}`.length);
  const title = formatTitle(pr.title, maxTitle, titleBudget);
  const header = `${icon} **[${label} #${pr.number}: ${title}](<${pr.html_url}>)**\nby @${user}`;
  const body = formatBody(pr.body, maxBody, Math.max(0, DISCORD_MAX_CONTENT - header.length));
  return buildWebhookPayload(`${header}${body}`);
}

/**
 * Build the Discord payload for an `issues` event.
 * @param {{ issue: { number: number, html_url: string, title: string, user: { login: string }, body?: string | null } }} event
 * @param {{ maxTitle?: number, maxBody?: number }} [limits]
 */
export function buildIssuePayload(event, { maxTitle = 100, maxBody = 250 } = {}) {
  const issue = event.issue;
  const user = escapeDiscordMarkdown(issue.user?.login ?? 'unknown');
  const titleBudget = Math.max(0, DISCORD_MAX_CONTENT - `🐛 **[Issue #${issue.number}: ](<${issue.html_url}>)**\nby @${user}`.length);
  const title = formatTitle(issue.title, maxTitle, titleBudget);
  const header = `🐛 **[Issue #${issue.number}: ${title}](<${issue.html_url}>)**\nby @${user}`;
  const body = formatBody(issue.body, maxBody, Math.max(0, DISCORD_MAX_CONTENT - header.length));
  return buildWebhookPayload(`${header}${body}`);
}

/**
 * Parse Discord's `Retry-After` (or `X-RateLimit-Reset-After`) header into milliseconds.
 * Supports numeric seconds (integer or float) and HTTP-date values, capped to `maxDelayMs`.
 * @param {{ headers?: { get?: (name: string) => string | null } }} response
 * @param {number} defaultDelayMs
 * @param {number} [maxDelayMs]
 * @returns {number}
 */
export function parseRetryAfterMs(response, defaultDelayMs, maxDelayMs = MAX_RETRY_AFTER_MS) {
  const raw = response?.headers?.get?.('retry-after') ?? response?.headers?.get?.('x-ratelimit-reset-after');
  if (!raw) {
    return defaultDelayMs;
  }
  const trimmed = String(raw).trim();
  const seconds = Number(trimmed);
  if (trimmed !== '' && Number.isFinite(seconds) && seconds >= 0) {
    return Math.min(Math.ceil(seconds * 1000), maxDelayMs);
  }
  const parsedDate = Date.parse(trimmed);
  if (Number.isFinite(parsedDate)) {
    return Math.min(Math.max(0, parsedDate - Date.now()), maxDelayMs);
  }
  return defaultDelayMs;
}

/**
 * Deliver a JSON payload to a Discord webhook URL with retries on transient errors
 * and HTTP 429 rate-limit `Retry-After` handling.
 * @param {string | undefined} webhook
 * @param {object} payload
 * @param {{ retries?: number, retryDelayMs?: number, maxRetryDelayMs?: number, fetchImpl?: typeof fetch, sleepImpl?: (ms: number) => Promise<void> }} [options]
 */
export async function postDiscordWebhook(
  webhook,
  payload,
  {
    retries = 2,
    retryDelayMs = 1000,
    maxRetryDelayMs = MAX_RETRY_AFTER_MS,
    fetchImpl = fetch,
    sleepImpl = (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
  } = {},
) {
  if (!webhook) {
    return { sent: false };
  }
  const serialized = JSON.stringify(payload);
  let lastError;
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    let waitMs = retryDelayMs;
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
      if (response.status === 429) {
        waitMs = parseRetryAfterMs(response, retryDelayMs, maxRetryDelayMs);
      } else if (response.status >= 400 && response.status < 500 && response.status !== 408) {
        // Non-retryable client error (e.g. 400 payload rejected, 401/403/404).
        throw lastError;
      }
    } catch (error) {
      if (error === lastError) {
        throw error;
      }
      lastError = error;
    }
    if (attempt < retries && waitMs > 0) {
      await sleepImpl(waitMs);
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
