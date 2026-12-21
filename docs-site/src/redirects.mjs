/**
 * Redirect map for moved or consolidated documentation pages.
 *
 * Keys are site-relative source paths (without basePath).
 * Values are either:
 *   - a target path string relative to basePath (e.g. 'start/install-bmad/'), or
 *   - an Astro redirect object `{ status, destination }` where `destination` is relative to basePath.
 *
 * @type {Record<string, string | { status?: number, destination: string }>}
 */
export const REDIRECTS = {
  '/how-to/install-bmad': 'start/install-bmad/',
  '/how-to/non-interactive-installation': 'start/install-bmad/',
  '/tutorials/getting-started': 'start/build-your-first-change/',
  '/how-to/get-answers-about-bmad': 'start/get-answers-about-bmad/',
  '/how-to/upgrade-to-v6': 'start/upgrade-from-v6/',
  '/how-to/quick-fixes': 'build/build-a-change/',
  '/explanation/build': 'build/build-a-change/',
  '/explanation/checkpoint-preview': 'build/walk-through-a-change/',
  '/plan/help-test-v7-previews': 'plan/set-up-the-ticket-tree/',
  '/build/review-a-completed-change': 'build/walk-through-a-change/',
  '/build/checkpoint-a-change': 'build/walk-through-a-change/',
  '/explanation/adversarial-review': 'build/review-a-change/',
  '/reference/testing': 'build/test-completed-work/',
  '/reference/build-auto': 'build/autonomous-development-loops/',
  '/reference/workflow-map': 'start/how-bmad-works/',
  '/reference/agents': 'reference/skills-and-agents/',
  '/reference/commands': 'reference/skills-and-agents/',
  '/reference/core-tools': 'reference/skills-and-agents/',
  '/reference/ingest-templates': 'clarify/clarify-the-idea/',
  '/explanation/advanced-elicitation': 'reference/skills-and-agents/',
  '/how-to/choose-a-development-path': 'start/how-bmad-works/',
  '/explanation/analysis-phase': 'clarify/clarify-the-idea/',
  '/explanation/brainstorming': 'clarify/clarify-the-idea/',
  '/explanation/forge-idea': 'clarify/clarify-the-idea/',
  '/how-to/pressure-test-an-idea': 'clarify/clarify-the-idea/',
  '/explanation/deep-recon': 'clarify/clarify-the-idea/',
  '/explanation/why-solutioning-matters': 'plan/design-ux-and-architecture/',
  '/explanation/preventing-agent-conflicts': 'plan/design-ux-and-architecture/',
  '/explanation/sprint-planning': 'plan/plan-an-epics-stories/',
  '/explanation/retrospective': 'learn/finish-an-epic/',
  '/plan/choose-a-planning-path': 'start/how-bmad-works/',
  '/plan/explore-and-validate-an-idea': 'clarify/clarify-the-idea/',
  '/plan/research-a-decision': 'clarify/clarify-the-idea/',
  '/plan/define-requirements-and-a-specification': 'plan/write-and-slice-the-initiative/',
  '/plan/break-work-into-stories-and-track-it': 'plan/plan-an-epics-stories/',
  '/build/finish-an-epic': 'learn/finish-an-epic/',
  '/how-to/established-projects': 'existing-codebases/start-in-an-existing-codebase/',
  '/explanation/established-projects-faq': 'existing-codebases/start-in-an-existing-codebase/',
  '/how-to/project-context': 'existing-codebases/set-and-maintain-project-context/',
  '/explanation/project-context': 'existing-codebases/set-and-maintain-project-context/',
  '/explanation/project-context-theory': 'existing-codebases/theory-of-project-context/',
  '/tutorials/getting-deeper': 'existing-codebases/getting-deeper/',
  '/how-to/customize-bmad': 'customize/customize-bmad/',
  '/explanation/named-agents': 'customize/customize-bmad/',
  '/how-to/expand-bmad-for-your-org': 'customize/adopt-bmad-across-a-team/',
  '/how-to/install-custom-modules': 'customize/add-modules/',
  '/reference/modules': 'customize/add-modules/',
  '/explanation/party-mode': 'customize/run-multi-agent-discussions/',
};

/**
 * Resolve redirect destinations against a deployment basePath for Astro's `redirects` config.
 *
 * @param {string} basePath - Normalized base path ending with '/' (e.g. '/' or '/BMAD-METHOD/').
 * @param {Record<string, string | { status?: number, destination: string }>} [redirects]
 * @returns {Record<string, string | { status?: number, destination: string }>}
 */
export function resolveRedirects(basePath, redirects = REDIRECTS) {
  return Object.fromEntries(
    Object.entries(redirects).map(([from, target]) => {
      if (typeof target === 'string') {
        return [from, `${basePath}${target.replace(/^\//, '')}`];
      }
      return [from, { ...target, destination: `${basePath}${target.destination.replace(/^\//, '')}` }];
    }),
  );
}
