// Discord notification formatting and webhook delivery helpers.
// Used by `.github/workflows/discord.yaml` via `actions/github-script@v8`.

import { extractAreaLabel } from './issue-labeler.mjs';

export const DISCORD_MAX_CONTENT = 2000;
export const DISCORD_MAX_EMBED_TITLE = 256;
export const DISCORD_MAX_EMBED_DESCRIPTION = 4096;
const DEFAULT_RELEASE_MAX_DESCRIPTION = 3800;
const RELEASE_EMBED_COLOR_STABLE = 0x22c55e;
const RELEASE_EMBED_COLOR_PRERELEASE = 0xf59e0b;
const MAX_RETRY_AFTER_MS = 30_000;
const GRAPHEME_SEGMENTER = new Intl.Segmenter('en', { granularity: 'grapheme' });
const MARKDOWN_SPECIAL_RE = /[[\]\\*_()`~]/g;
const WRAPPED_URL_RE = /<https?:\/\/[^\s<>]+>/g;
const URL_CANDIDATE_RE = /<https?:\/\/[^\s<>]+>|https?:\/\/[^\s<>]+/g;
const TRAILING_URL_RE = /<?https?:\/\/\S*$/;

const IGNORED_BOT_LOGINS = new Set([
  'dependabot[bot]',
  'renovate[bot]',
  'github-actions[bot]',
]);

const CONTRIBUTOR_CALLOUT_LABELS = new Map([
  ['help wanted', { icon: '🤝', heading: 'Help Wanted' }],
  ['good first issue', { icon: '🌱', heading: 'Good First Issue' }],
]);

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

function extractDelimitedUrl(raw, openChar, closeChar) {
  let depth = 0;
  let end = 0;
  while (end < raw.length) {
    const ch = raw[end];
    if (ch === openChar) {
      depth += 1;
    } else if (ch === closeChar) {
      if (depth === 0) {
        break;
      }
      depth -= 1;
    }
    end += 1;
  }
  return raw.slice(0, end);
}

/**
 * Wrap bare http(s) URLs in `<...>` to suppress Discord auto-embeds, excluding
 * enclosing `(...)` or `[...]` delimiters (including Markdown `[label](url)` links)
 * while preserving characters inside bare URLs and balanced delimiters in URLs.
 * @param {string} text
 * @returns {string}
 */
export function wrapUrls(text) {
  const input = String(text ?? '');
  const re = new RegExp(URL_CANDIDATE_RE.source, 'g');
  let out = '';
  let lastIndex = 0;
  let match;
  while ((match = re.exec(input)) !== null) {
    const start = match.index;
    const token = match[0];
    out += input.slice(lastIndex, start);
    if (token.startsWith('<') && token.endsWith('>')) {
      out += token;
      lastIndex = start + token.length;
    } else {
      const prevChar = start > 0 ? input[start - 1] : '';
      let url = token;
      if (prevChar === '(') {
        url = extractDelimitedUrl(token, '(', ')');
      } else if (prevChar === '[') {
        url = extractDelimitedUrl(token, '[', ']');
      }
      out += `<${url}>`;
      lastIndex = start + url.length;
      re.lastIndex = lastIndex;
    }
  }
  out += input.slice(lastIndex);
  return out;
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
 * Format compact inline pills for repository name and prioritized labels.
 * @param {Array<string | { name?: string }> | undefined} labels
 * @param {string | undefined} repoName
 * @returns {string}
 */
export function formatLabelPills(labels, repoName) {
  const pills = [];
  if (repoName) {
    pills.push(`\`${repoName}\``);
  }
  const names = (labels ?? [])
    .map((l) => (typeof l === 'string' ? l : l?.name))
    .filter(Boolean);
  const prioritized = [
    ...names.filter((n) => n.startsWith('area:')),
    ...names.filter((n) => n.startsWith('type:')),
    ...names.filter((n) => n === 'help wanted' || n === 'good first issue'),
  ].slice(0, 4);
  for (const tag of prioritized) {
    pills.push(`\`${tag}\``);
  }
  return pills.length > 0 ? `${pills.join(' ')} ` : '';
}

/**
 * Build a Discord webhook payload with native mention suppression and a hard
 * 2,000-character content cap (grapheme-safe).
 * @param {string} content
 * @param {{ allowedRoles?: string[] }} [options]
 * @returns {{ content: string, allowed_mentions: { parse: string[], roles?: string[] } }}
 */
export function buildWebhookPayload(content, { allowedRoles = [] } = {}) {
  const { text } = clampToCharBudget(String(content ?? ''), DISCORD_MAX_CONTENT, '...');
  return {
    content: text,
    allowed_mentions: allowedRoles.length > 0 ? { parse: [], roles: allowedRoles } : { parse: [] },
  };
}

/**
 * Return true for automated dependency/CI bot logins whose PRs should not spam Discord.
 * @param {string | null | undefined} login
 * @returns {boolean}
 */
export function isIgnoredBot(login) {
  return IGNORED_BOT_LOGINS.has(String(login ?? '').toLowerCase());
}

/**
 * Build the Discord payload for a `pull_request` event.
 * @param {{ action: string, repository?: { name?: string }, pull_request: { merged?: boolean, number: number, html_url: string, title: string, user: { login: string }, labels?: Array<{ name?: string }>, body?: string | null } }} event
 * @param {{ maxTitle?: number, maxBody?: number }} [limits]
 */
export function buildPullRequestPayload(event, { maxTitle = 100, maxBody = 250 } = {}) {
  const pr = event.pull_request;
  if (isIgnoredBot(pr?.user?.login)) {
    return null;
  }
  let icon = '❌';
  let label = 'Closed';
  if (event.action === 'opened') {
    icon = '🔀';
    label = 'New PR';
  } else if (event.action === 'closed' && pr.merged) {
    icon = '🎉';
    label = 'Merged';
  }
  const pills = formatLabelPills(pr.labels, event.repository?.name);
  const user = escapeDiscordMarkdown(pr.user?.login ?? 'unknown');
  const titleBudget = Math.max(0, DISCORD_MAX_CONTENT - `${icon} ${pills}**[${label} #${pr.number}: ](<${pr.html_url}>)**\nby @${user}`.length);
  const title = formatTitle(pr.title, maxTitle, titleBudget);
  const header = `${icon} ${pills}**[${label} #${pr.number}: ${title}](<${pr.html_url}>)**\nby @${user}`;
  const body = formatBody(pr.body, maxBody, Math.max(0, DISCORD_MAX_CONTENT - header.length));
  return buildWebhookPayload(`${header}${body}`);
}

function mergeIssueFormAreaLabel(labels, body) {
  const base = Array.isArray(labels) ? [...labels] : [];
  const formArea = extractAreaLabel(body);
  if (!formArea) {
    return base;
  }
  const hasArea = base.some((l) => String(typeof l === 'string' ? l : l?.name ?? '').toLowerCase() === formArea);
  if (!hasArea) {
    base.push({ name: formArea });
  }
  return base;
}

/**
 * Build the Discord payload for an `issues` event (`opened` or contributor `labeled` callout).
 * @param {{ action?: string, label?: { name?: string }, repository?: { name?: string }, issue: { number: number, html_url: string, title: string, user: { login: string }, labels?: Array<{ name?: string }>, body?: string | null } }} event
 * @param {{ maxTitle?: number, maxBody?: number }} [limits]
 */
export function buildIssuePayload(event, { maxTitle = 100, maxBody = 250 } = {}) {
  const issue = event.issue;
  if (isIgnoredBot(issue?.user?.login)) {
    return null;
  }
  const user = escapeDiscordMarkdown(issue.user?.login ?? 'unknown');
  const effectiveLabels = mergeIssueFormAreaLabel(issue.labels, issue.body);

  if (event.action === 'labeled') {
    const addedName = String(event.label?.name ?? '').toLowerCase();
    const callout = CONTRIBUTOR_CALLOUT_LABELS.get(addedName);
    if (!callout) {
      return null;
    }
    const pills = formatLabelPills(effectiveLabels, event.repository?.name);
    const titleBudget = Math.max(
      0,
      DISCORD_MAX_CONTENT - `${callout.icon} ${pills}**[${callout.heading} #${issue.number}: ](<${issue.html_url}>)**\nOpen for community PRs (by @${user})`.length,
    );
    const title = formatTitle(issue.title, maxTitle, titleBudget);
    const header = `${callout.icon} ${pills}**[${callout.heading} #${issue.number}: ${title}](<${issue.html_url}>)**\nOpen for community PRs (by @${user})`;
    const body = formatBody(issue.body, maxBody, Math.max(0, DISCORD_MAX_CONTENT - header.length));
    return buildWebhookPayload(`${header}${body}`);
  }

  if (event.action && event.action !== 'opened') {
    return null;
  }

  const pills = formatLabelPills(effectiveLabels, event.repository?.name);
  const titleBudget = Math.max(0, DISCORD_MAX_CONTENT - `🐛 ${pills}**[Issue #${issue.number}: ](<${issue.html_url}>)**\nby @${user}`.length);
  const title = formatTitle(issue.title, maxTitle, titleBudget);
  const header = `🐛 ${pills}**[Issue #${issue.number}: ${title}](<${issue.html_url}>)**\nby @${user}`;
  const body = formatBody(issue.body, maxBody, Math.max(0, DISCORD_MAX_CONTENT - header.length));
  return buildWebhookPayload(`${header}${body}`);
}

/**
 * Format Markdown release notes for a Discord embed description.
 * Preserves Discord-supported Markdown (bold, code, links, lists, H3 headings)
 * and trims cleanly at a line boundary when notes exceed `maxChars`.
 * @param {string | null | undefined} rawBody
 * @param {{ htmlUrl?: string, maxChars?: number }} [options]
 * @returns {string}
 */
export function formatReleaseNotes(
  rawBody,
  { htmlUrl = '', maxChars = DEFAULT_RELEASE_MAX_DESCRIPTION } = {},
) {
  const limit = Math.min(maxChars, DISCORD_MAX_EMBED_DESCRIPTION);
  const raw = String(rawBody ?? '').replaceAll('\r\n', '\n').trim();
  if (!raw) {
    return htmlUrl ? `[View release notes on GitHub](${htmlUrl})` : '';
  }

  const lines = raw.split('\n');
  // Drop a redundant leading version heading (e.g. "## v7.2.1 - 2026-12-06") since the embed title shows it.
  if (/^#{1,2}\s+v?\d+\.\d+/i.test(lines[0].trim())) {
    lines.shift();
    while (lines.length > 0 && !lines[0].trim()) {
      lines.shift();
    }
  }

  const formatted = [];
  let openFence = null;
  for (const line of lines) {
    const fenceMatch = /^\s*(`{3,}|~{3,})/.exec(line);
    if (fenceMatch) {
      const marker = fenceMatch[1];
      if (!openFence) {
        openFence = marker[0].repeat(marker.length);
        formatted.push({ text: line, isHeading: false, fenceOpens: openFence, fenceCloses: false });
      } else if (marker[0] === openFence[0] && marker.length >= openFence.length && /^\s*(`{3,}|~{3,})\s*$/.test(line)) {
        openFence = null;
        formatted.push({ text: line, isHeading: false, fenceOpens: null, fenceCloses: true });
      } else {
        formatted.push({ text: line, isHeading: false, fenceOpens: null, fenceCloses: false });
      }
      continue;
    }
    if (openFence) {
      formatted.push({ text: line, isHeading: false, fenceOpens: null, fenceCloses: false });
      continue;
    }
    const heading = /^(#{1,6})\s+(.+?)\s*$/.exec(line);
    if (heading) {
      const level = heading[1].length;
      const text = heading[2];
      formatted.push({ text: level <= 3 ? `### ${text}` : `**${text}**`, isHeading: true, fenceOpens: null, fenceCloses: false });
      continue;
    }
    // Convert asterisk list items to `- ` so Discord never confuses them with italics.
    formatted.push({
      text: line.replace(/^(\s*)\*\s+/, '$1- '),
      isHeading: false,
      fenceOpens: null,
      fenceCloses: false,
    });
  }

  const joined = formatted.map((entry) => entry.text).join('\n').trim();
  if (joined.length <= limit) {
    return joined;
  }

  const suffix = htmlUrl ? `\n\n… [Read the full release notes on GitHub](${htmlUrl})` : '\n\n…';
  const budget = Math.max(0, limit - suffix.length);
  const kept = [];
  let used = 0;
  let keptFence = null;
  for (const entry of formatted) {
    const nextFence = entry.fenceOpens ?? (entry.fenceCloses ? null : keptFence);
    const closeReserve = nextFence ? nextFence.length + 1 : 0;
    const addition = kept.length === 0 ? entry.text.length : entry.text.length + 1;
    if (used + addition + closeReserve > budget) {
      break;
    }
    kept.push(entry);
    used += addition;
    keptFence = nextFence;
  }

  // Drop trailing blank lines, orphaned headings (H1-H6), or an opening fence with no body lines after it.
  while (kept.length > 0) {
    const last = kept[kept.length - 1];
    if (!last.text.trim() || last.isHeading || last.fenceOpens) {
      if (last.fenceOpens) {
        keptFence = null;
      }
      kept.pop();
    } else {
      break;
    }
  }

  if (kept.length === 0) {
    return `${clampToCharBudget(joined, budget, '').text.trimEnd()}${suffix}`;
  }
  const body = kept.map((entry) => entry.text).join('\n').trimEnd();
  const closing = keptFence ? `\n${keptFence}` : '';
  return `${body}${closing}${suffix}`;
}

/**
 * Build the Discord payload for a published `release` event using a role-ping
 * header above a formatted Discord embed.
 * @param {{ repository?: { name?: string }, release?: { draft?: boolean, prerelease?: boolean, tag_name?: string, name?: string, html_url: string, body?: string | null, assets?: Array<{name: string, content_type: string, browser_download_url: string}> } }} event
 * @param {{ maxDescription?: number, releaseAlertsRoleId?: string }} [options]
 */
export function buildReleasePayload(
  event,
  { maxDescription = DEFAULT_RELEASE_MAX_DESCRIPTION, releaseAlertsRoleId = '' } = {},
) {
  const release = event.release;
  if (!release || release.draft) {
    return null;
  }
  const repoName = event.repository?.name ?? 'BMAD-METHOD';
  const tag = String(release.tag_name ?? '').trim();
  const rawName = String(release.name ?? '').trim();
  let releaseTitle;
  if (rawName && tag && rawName.toLowerCase() === tag.toLowerCase()) {
    releaseTitle = `${repoName} ${tag}`;
  } else if (rawName && tag && rawName.toLowerCase().includes(tag.toLowerCase())) {
    releaseTitle = rawName;
  } else if (rawName && tag) {
    releaseTitle = `${repoName} ${tag} — ${rawName}`;
  } else if (rawName) {
    releaseTitle = rawName;
  } else {
    releaseTitle = tag ? `${repoName} ${tag}` : `${repoName} Release`;
  }

  const isPrerelease = Boolean(release.prerelease);
  const icon = isPrerelease ? '🧪' : '🚀';
  const prereleaseBadge = isPrerelease ? '`prerelease` ' : '';
  const ping = !isPrerelease && releaseAlertsRoleId ? `<@&${releaseAlertsRoleId}> ` : '';
  const allowedRoles = !isPrerelease && releaseAlertsRoleId ? [releaseAlertsRoleId] : [];
  const escapedTitle = escapeDiscordMarkdown(releaseTitle);
  const content = `${icon} ${ping}${prereleaseBadge}**${escapedTitle}** is live!`;

  const embedTitle = clampToCharBudget(releaseTitle, DISCORD_MAX_EMBED_TITLE, '...').text;
  const description = formatReleaseNotes(release.body, {
    htmlUrl: release.html_url,
    maxChars: maxDescription,
  });

  const cover = release.assets?.find(
    (asset) => /^BMad-\d+\.\d+-\d+-Comic\.png$/.test(asset.name)
      && asset.content_type === 'image/png'
      && asset.browser_download_url?.startsWith('https://github.com/'),
  );
  const payload = buildWebhookPayload(content, { allowedRoles });
  return {
    ...payload,
    embeds: [
      {
        title: embedTitle,
        url: release.html_url,
        description,
        ...(cover ? { image: { url: cover.browser_download_url } } : {}),
        color: isPrerelease ? RELEASE_EMBED_COLOR_PRERELEASE : RELEASE_EMBED_COLOR_STABLE,
        footer: {
          text: `${repoName} • Full release notes & diff on GitHub`,
        },
      },
    ],
  };
}

/**
 * Build the Discord payload for a `discussion` event (`created` or `answered`).
 * @param {{ action?: string, repository?: { name?: string }, discussion?: { number: number, html_url: string, title: string, category?: { name?: string }, user?: { login?: string }, body?: string | null } }} event
 * @param {{ maxTitle?: number, maxBody?: number }} [limits]
 */
export function buildDiscussionPayload(event, { maxTitle = 100, maxBody = 250 } = {}) {
  const discussion = event.discussion;
  if (!discussion || (event.action !== 'created' && event.action !== 'answered')) {
    return null;
  }
  const category = discussion.category?.name ?? 'Discussion';
  const isShowAndTell = category.toLowerCase() === 'show and tell';
  const icon = event.action === 'answered' ? '✅' : isShowAndTell ? '🔥' : '💬';
  const verb = event.action === 'answered' ? 'Answered' : category;
  const repoPill = event.repository?.name ? `\`${event.repository.name}\` ` : '';
  const user = escapeDiscordMarkdown(discussion.user?.login ?? 'unknown');
  const titleBudget = Math.max(0, DISCORD_MAX_CONTENT - `${icon} ${repoPill}**[${verb} #${discussion.number}: ](<${discussion.html_url}>)**\nby @${user}`.length);
  const title = formatTitle(discussion.title, maxTitle, titleBudget);
  const header = `${icon} ${repoPill}**[${verb} #${discussion.number}: ${title}](<${discussion.html_url}>)**\nby @${user}`;
  const body = formatBody(discussion.body, maxBody, Math.max(0, DISCORD_MAX_CONTENT - header.length));
  return {
    channel: isShowAndTell && event.action === 'created' ? 'showcase' : 'github_feed',
    payload: buildWebhookPayload(`${header}${body}`),
  };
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
 * @param {object | null} payload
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
  if (!webhook || !payload) {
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
 * @param {{ webhook?: string, releasesWebhook?: string, showcaseWebhook?: string, releaseAlertsRoleId?: string, maxTitle?: number, maxBody?: number, fetchImpl?: typeof fetch, sleepImpl?: (ms: number) => Promise<void> }} options
 */
export async function notifyFromContext(
  context,
  {
    webhook = '',
    releasesWebhook = '',
    showcaseWebhook = '',
    releaseAlertsRoleId = '',
    maxTitle = 100,
    maxBody = 250,
    fetchImpl = fetch,
    sleepImpl,
  } = {},
) {
  let targetWebhook = webhook;
  let body = null;
  if (context.eventName === 'pull_request' || context.eventName === 'pull_request_target') {
    body = buildPullRequestPayload(context.payload, { maxTitle, maxBody });
  } else if (context.eventName === 'issues') {
    body = buildIssuePayload(context.payload, { maxTitle, maxBody });
  } else if (context.eventName === 'release') {
    targetWebhook = releasesWebhook || webhook;
    body = buildReleasePayload(context.payload, { releaseAlertsRoleId });
  } else if (context.eventName === 'discussion') {
    const built = buildDiscussionPayload(context.payload, { maxTitle, maxBody });
    if (built) {
      targetWebhook = built.channel === 'showcase' && showcaseWebhook ? showcaseWebhook : webhook;
      body = built.payload;
    }
  } else {
    throw new Error(`Unsupported event for Discord notification: ${context.eventName}`);
  }
  if (!body || !targetWebhook) {
    return { sent: false };
  }
  return postDiscordWebhook(targetWebhook, body, { fetchImpl, ...(sleepImpl ? { sleepImpl } : {}) });
}
