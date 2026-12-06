// Extracts a validated `area:*` label from GitHub Issue Form submissions.

export const ALLOWED_AREA_LABELS = new Set([
  'area:core',
  'area:planning',
  'area:ux',
  'area:tickets',
  'area:build',
  'area:toolsmith',
  'area:evals',
  'area:docs',
  'area:installer',
  'area:ide-tool',
  'area:migration',
  'area:founder',
  'area:creative',
]);

const AREA_SECTION_RE = /###\s+Module or Area\s*\r?\n+\s*([^\r\n]+)/i;
const AREA_TAG_RE = /\((area:[a-z0-9-]+)\)/i;

/**
 * Parse the `### Module or Area` field of a GitHub Issue Form body and return
 * an allowlisted `area:*` label or `null`.
 * @param {string | null | undefined} body
 * @returns {string | null}
 */
export function extractAreaLabel(body) {
  if (!body) {
    return null;
  }
  const sectionMatch = String(body).match(AREA_SECTION_RE);
  if (!sectionMatch) {
    return null;
  }
  const tagMatch = sectionMatch[1].match(AREA_TAG_RE);
  if (!tagMatch) {
    return null;
  }
  const candidate = tagMatch[1].toLowerCase();
  return ALLOWED_AREA_LABELS.has(candidate) ? candidate : null;
}
