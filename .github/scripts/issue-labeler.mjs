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

/**
 * Compute area label additions and removals for an `issues` opened/edited event.
 * Only removes a previously form-selected `area:*` label when the form choice
 * changes (including to `Not sure / Other`), preserving maintainer-added labels.
 * @param {{ action?: string, body?: string | null, previousBody?: string | null, existingLabels?: Array<string | { name?: string }> }} params
 * @returns {{ toAdd: string[], toRemove: string[] }}
 */
export function computeAreaLabelChanges({ action, body, previousBody, existingLabels = [] }) {
  const existing = new Set(
    existingLabels
      .map((l) => (typeof l === 'string' ? l : l?.name ?? ''))
      .filter(Boolean)
      .map((name) => name.toLowerCase()),
  );
  const nextArea = extractAreaLabel(body);
  const prevArea = action === 'edited' ? extractAreaLabel(previousBody) : null;

  const toRemove = prevArea && prevArea !== nextArea && existing.has(prevArea) ? [prevArea] : [];
  const toAdd = nextArea && !existing.has(nextArea) ? [nextArea] : [];
  return { toAdd, toRemove };
}
