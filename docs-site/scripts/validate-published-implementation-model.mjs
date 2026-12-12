import fs from 'node:fs';
import path from 'node:path';

const FORBIDDEN_TERMS = [
  /\bbmad-(?:quick-dev|dev-auto|build-auto|qa-generate-e2e-tests)\b/gi,
  /\bQuick[ -]?Dev\b/gi,
  /(?<![a-z0-9-])Dev[ -]?Auto\b/gi,
  /\bbmad-(?:create|dev)-story\b/gi,
  /\b(?:create-story|dev-story)\b/gi,
  /\b(?:Create Story|Dev Story)\b/g,
  /\b(?:createStory|devStory|create_story|dev_story)\b/g,
  /\bquick[ -]?flow\b/gi,
  /flux rapide|parcours parallèle/gi,
  /paralelní cesta/gi,
  /luồng nhanh|nhánh nhanh/gi,
  /快速流程|并行快线/g,
];

// Upgrade from BMad v6 maps each retired v6 skill to its v7 replacement, so it may name them.
const PAGES_ALLOWED_TO_NAME_RETIRED_SKILLS = new Set(['start/upgrade-from-v6/index.html', 'start/upgrade-from-v6.md']);

export function validatePublishedImplementationModel(siteDir) {
  const findings = findObsoleteImplementationTerms(siteDir);
  if (findings.length > 0) {
    const details = findings.map(({ file, line, match }) => `${file}:${line}: ${match}`).join('\n  ');
    throw new Error(`Obsolete implementation terminology found in deployable documentation:\n  ${details}`);
  }
}

export function findObsoleteImplementationTerms(siteDir) {
  const findings = [];

  for (const filePath of getPublishedTextFiles(siteDir)) {
    if (PAGES_ALLOWED_TO_NAME_RETIRED_SKILLS.has(path.relative(siteDir, filePath).split(path.sep).join('/'))) continue;
    const content = fs.readFileSync(filePath, 'utf-8');
    for (const pattern of FORBIDDEN_TERMS) {
      for (const match of content.matchAll(pattern)) {
        findings.push({
          file: path.relative(siteDir, filePath),
          line: content.slice(0, match.index).split('\n').length,
          match: match[0],
        });
      }
    }
  }

  return findings;
}

function getPublishedTextFiles(dir) {
  return fs
    .readdirSync(dir, { recursive: true, withFileTypes: true })
    .filter((entry) => entry.isFile() && /\.(?:html|md|txt|xml|json|svg)$/i.test(entry.name))
    .map((entry) => path.join(entry.parentPath, entry.name));
}
