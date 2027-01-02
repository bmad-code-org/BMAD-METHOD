/**
 * Shared Starlight sidebar configuration and derived section eyebrow labels.
 *
 * Imported by both `astro.config.mjs` and `src/components/PageTitle.astro` so
 * section labels stay synchronized with the sidebar without a duplicate map.
 */

export const SIDEBAR = [
  {
    label: 'Start',
    collapsed: false,
    items: [
      {
        label: 'Welcome',
        slug: 'index',
      },
      {
        label: 'The BMad Agent',
        slug: 'start/the-bmad-agent',
      },
      {
        label: 'BMad Journeys',
        slug: 'start/journeys',
      },
      {
        label: 'How BMad Works',
        slug: 'start/how-bmad-works',
      },
      {
        label: 'Install BMad',
        slug: 'start/install-bmad',
      },
      {
        label: 'Security and Trust',
        slug: 'start/security-and-trust',
      },
      {
        label: 'Upgrade from v6',
        slug: 'start/upgrade-from-v6',
      },
      {
        label: 'Build Your First Change',
        slug: 'start/build-your-first-change',
      },
      {
        label: 'Walk Through Three Routes',
        slug: 'start/walk-through-three-routes',
      },
      {
        label: 'Walk Through an Existing Codebase',
        slug: 'start/walk-through-an-existing-codebase',
      },
      {
        label: 'Why BMad Works This Way',
        slug: 'start/why-bmad-works-this-way',
      },
      {
        label: 'Get Answers About BMad',
        slug: 'start/get-answers-about-bmad',
      },
    ],
  },
  {
    label: 'Scenarios',
    collapsed: false,
    items: [
      {
        label: 'Make a Small Change',
        slug: 'scenarios/make-a-small-change',
      },
      {
        label: 'Build from a Conversation',
        slug: 'scenarios/build-from-a-conversation',
      },
      {
        label: 'Turn a Prototype into a Product',
        slug: 'scenarios/turn-a-prototype-into-a-product',
      },
      {
        label: 'Plan a Feature as a Team',
        slug: 'scenarios/plan-a-feature-as-a-team',
      },
      {
        label: 'Change an Existing Codebase',
        slug: 'scenarios/change-an-existing-codebase',
      },
    ],
  },
  {
    label: 'Clarify',
    collapsed: false,
    items: [
      {
        label: 'Clarify the Idea',
        slug: 'clarify/clarify-the-idea',
      },
      {
        label: 'Advanced Elicitation',
        slug: 'clarify/advanced-elicitation',
      },
    ],
  },
  {
    label: 'Plan',
    collapsed: false,
    items: [
      {
        label: 'Plan the Work',
        slug: 'plan/plan-the-work',
      },
      {
        label: 'Write a PRD',
        slug: 'plan/write-a-prd',
      },
      {
        label: 'Write and Slice the Initiative',
        slug: 'plan/write-and-slice-the-initiative',
      },
      {
        label: 'Design UX and Architecture',
        slug: 'plan/design-ux-and-architecture',
      },
      {
        label: "Plan an Epic's Stories",
        slug: 'plan/plan-an-epics-stories',
      },
      {
        label: 'Plan Inside an Organization',
        slug: 'plan/plan-inside-an-organization',
      },
      {
        label: 'Set Up the Ticket Tree',
        slug: 'plan/set-up-the-ticket-tree',
      },
      {
        label: 'Prepare Long Documents for Agents',
        slug: 'plan/prepare-long-documents-for-agents',
      },
    ],
  },
  {
    label: 'Build and Verify',
    collapsed: false,
    items: [
      {
        label: 'Build and Verify',
        slug: 'build/build-and-verify',
      },
      {
        label: 'Build a Change',
        slug: 'build/build-a-change',
      },
      {
        label: 'Review a Change',
        slug: 'build/review-a-change',
      },
      {
        label: 'Walk Through a Change',
        slug: 'build/walk-through-a-change',
      },
      {
        label: 'Test Completed Work',
        slug: 'build/test-completed-work',
      },
      {
        label: 'Autonomous Development Loops',
        slug: 'build/autonomous-development-loops',
      },
    ],
  },
  {
    label: 'Learn and Adjust',
    collapsed: false,
    items: [
      {
        label: 'Learn and Adjust',
        slug: 'learn/learn-and-adjust',
      },
      {
        label: 'Finish an Epic',
        slug: 'learn/finish-an-epic',
      },
    ],
  },
  {
    label: 'Pro Tips',
    collapsed: true,
    items: [
      { label: 'All Pro Tips', slug: 'tips' },
      { label: 'Conversational BMad Routing', slug: 'tips/conversational-bmad-routing' },
      { label: 'Inline Skill Steering and Modes', slug: 'tips/inline-skill-steering-and-modes' },
      { label: 'External CLI Second Opinions', slug: 'tips/external-cli-second-opinion' },
      { label: 'AGENTS.md Only and IDE Guardrails', slug: 'tips/agents-md-only-and-ide-guardrails' },
      { label: 'Repo-Native Docs for Agents', slug: 'tips/repo-docs-for-agents' },
      { label: 'Large Inputs: Ingest and Indexing', slug: 'tips/large-input-ingest-and-single-file-indexing' },
    ],
  },
  {
    label: 'Agents',
    collapsed: true,
    items: [
      { label: 'Meet the Agents', slug: 'agents/agents' },
      { label: 'Mary, Business Analyst', slug: 'agents/mary-analyst' },
      { label: 'John, Product Manager', slug: 'agents/john-pm' },
      { label: 'Sofia, Product Owner', slug: 'agents/sofia-po' },
      { label: 'Sally, UX Designer', slug: 'agents/sally-ux-designer' },
      { label: 'Winston, System Architect', slug: 'agents/winston-architect' },
      { label: 'Amelia, Developer', slug: 'agents/amelia-dev' },
    ],
  },
  {
    label: 'Existing Codebases',
    collapsed: true,
    items: [
      {
        label: 'Start in an Existing Codebase',
        slug: 'existing-codebases/start-in-an-existing-codebase',
      },
      {
        label: 'Set and Maintain Project Context',
        slug: 'existing-codebases/set-and-maintain-project-context',
      },
      {
        label: 'Getting Deeper',
        slug: 'existing-codebases/getting-deeper',
      },
      {
        label: 'The Theory of Project Context',
        slug: 'existing-codebases/theory-of-project-context',
      },
    ],
  },
  {
    label: 'Customize and Extend',
    collapsed: true,
    items: [
      {
        label: 'Customize BMad',
        slug: 'customize/customize-bmad',
      },
      {
        label: 'Adopt BMad Across a Team',
        slug: 'customize/adopt-bmad-across-a-team',
      },
      {
        label: 'Add Modules',
        slug: 'customize/add-modules',
      },
      {
        label: 'Run Multi-Agent Discussions',
        slug: 'customize/run-multi-agent-discussions',
      },
      {
        label: 'How Facilitation Templates Work',
        slug: 'customize/how-document-templates-work',
      },
      {
        label: 'Customize Facilitation for Your Team',
        slug: 'customize/customize-a-document-for-your-team',
      },
      {
        label: 'Write a Facilitation Template',
        slug: 'customize/write-a-document-template',
      },
    ],
  },
  {
    label: 'Founder',
    collapsed: true,
    items: [
      { label: 'Founder', slug: 'founder/founder' },
      { label: 'Money, Fundraising, and Pitch Room', slug: 'founder/numbers-and-pitch-room' },
    ],
  },
  {
    label: 'Creative',
    collapsed: true,
    items: [
      { label: 'Creative', slug: 'creative/creative' },
      { label: 'Voice, Writing, and Studio Rooms', slug: 'creative/voice-lint-and-rooms' },
    ],
  },
  {
    label: 'Toolsmith',
    collapsed: true,
    items: [
      {
        label: 'Getting Started',
        items: [
          { label: 'Toolsmith', slug: 'toolsmith/toolsmith' },
          { label: 'Install and Upgrade', slug: 'toolsmith/install-toolsmith' },
          { label: 'Meet Smithy', slug: 'toolsmith/meet-smithy' },
          { label: 'Build Your First Skill', slug: 'toolsmith/build-your-first-skill' },
        ],
      },
      {
        label: 'Build with Smithy',
        items: [
          { label: 'Ways to Build a Skill', slug: 'toolsmith/approaches' },
          { label: 'Shapes of a Skill', slug: 'toolsmith/shapes' },
          { label: 'Work on an Existing Skill', slug: 'toolsmith/modes' },
        ],
      },
      {
        label: 'Test with BMad Eval',
        items: [
          { label: 'Choose an Eval', slug: 'toolsmith/bmad-eval' },
          { label: 'Sessions, Models and Cleanrooms', slug: 'toolsmith/test-environments' },
          { label: 'Single Evals', slug: 'toolsmith/single-evals' },
          { label: 'Trigger Evals and Tuning', slug: 'toolsmith/trigger-evals' },
          { label: 'What Ghost Evals Reveal', slug: 'toolsmith/ghost-evals' },
          { label: 'Design a Ghost Gauntlet', slug: 'toolsmith/gauntlets' },
          { label: 'Grade and Review Results', slug: 'toolsmith/grading' },
        ],
      },
      {
        label: 'Improve with BMad Optimize',
        items: [
          { label: 'Compare Alternatives', slug: 'toolsmith/bmad-optimize' },
          { label: 'Hill Climbing', slug: 'toolsmith/hill-climbing' },
          { label: 'Ablation', slug: 'toolsmith/ablation' },
        ],
      },
      {
        label: 'Recipes and Field Notes',
        items: [
          { label: 'Experiments to Try', slug: 'toolsmith/recipes' },
          { label: 'Red Team a Workflow', slug: 'toolsmith/red-teaming' },
          { label: 'Built with Toolsmith', slug: 'toolsmith/built-with-toolsmith' },
          { label: 'How Toolsmith Tested Itself', slug: 'toolsmith/case-study' },
        ],
      },
      {
        label: 'Skill Craft',
        items: [
          { label: 'Write a Good Skill', slug: 'toolsmith/write-a-good-skill' },
          { label: 'Subagent Patterns', slug: 'toolsmith/subagent-patterns' },
          { label: 'Make a Skill Customizable', slug: 'toolsmith/make-a-skill-customizable' },
          { label: 'Agents with Memory', slug: 'toolsmith/agents-with-memory' },
        ],
      },
      {
        label: 'Share and Distribute',
        items: [
          { label: 'Modules and Registration', slug: 'toolsmith/modules' },
          { label: 'Distribute Your Module', slug: 'toolsmith/distribute-your-module' },
          { label: 'Migrate an Old Module', slug: 'toolsmith/migrate-an-old-module' },
        ],
      },
    ],
  },
  {
    label: 'Reference',
    collapsed: true,
    items: [{ autogenerate: { directory: 'reference' } }],
  },
  // TEA docs moved to standalone module site; keep BMM sidebar focused.
  {
    label: 'BMad Ecosystem',
    collapsed: false,
    items: [
      {
        label: 'Test Architect (TEA)',
        link: 'https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/',
        attrs: { target: '_blank' },
      },
      {
        label: 'BMad Loop',
        link: 'https://github.com/bmad-code-org/bmad-loop',
        attrs: { target: '_blank' },
      },
      {
        label: 'Game Dev Studio',
        link: 'https://game-dev-studio-docs.bmad-method.org/',
        attrs: { target: '_blank' },
      },
    ],
  },
];

/**
 * Derive a map from top-level content directory (e.g. `'build'`) to its
 * top-level Starlight sidebar group label (e.g. `'Build and Verify'`).
 *
 * @param {typeof SIDEBAR} [sidebar]
 * @returns {Record<string, string>}
 */
export function buildSectionLabels(sidebar = SIDEBAR) {
  /** @type {Record<string, string>} */
  const sections = {};

  for (const group of sidebar) {
    if (!group?.label || !Array.isArray(group.items)) continue;
    collectSectionDirs(group.items, group.label, sections);
  }

  return sections;
}

function collectSectionDirs(items, label, sections) {
  for (const item of items) {
    if (typeof item?.slug === 'string' && item.slug.includes('/')) {
      const dir = item.slug.split('/')[0];
      if (!(dir in sections)) sections[dir] = label;
    } else if (typeof item?.autogenerate?.directory === 'string') {
      const dir = item.autogenerate.directory.split('/')[0];
      if (dir && !(dir in sections)) sections[dir] = label;
    } else if (Array.isArray(item?.items)) {
      collectSectionDirs(item.items, label, sections);
    }
  }
}

export const SECTION_LABELS = buildSectionLabels(SIDEBAR);
