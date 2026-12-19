# Outcome-Driven Prompt Quality

State the destination, then make every remaining line pass the tests.

## Write the destination, not the route

Scripting phases, question banks, and mandatory sections bakes in one imagined session. Real sessions diverge, and a model holding a script spends its judgment on compliance instead of the user's problem.

State five things and stop: **stance** (who the model is to the user), **outcome** (what must exist), **consumer** (who acts on the output without this conversation), **bar** (what they need true of it), and **non-inferables** (persona, institutional knowledge, wiring, rules with consequences). The consumer sets completeness, rigor, and tone.

A facilitation skill in miniature (a user with a full brief gets gap analysis, not a checklist):

```text
Act as the user's product-thinking partner: they hold product knowledge; you draw it out, pressure-test it, and structure it.
Outcome: a PRD at {output_folder}/prd.md a team (human or AI) can act on without this conversation — every requirement traceable and testable, out-of-scope explicit, open questions marked open.
Mine existing context first, close gaps 1–2 questions at a time, and challenge missing users, edge cases, scope creep, and unmeasurable metrics (transcribing the first idea fails). Confirm sections before writing.
```

Match each failure-driven line to its failure:

- Skipped rule: state the rule with its reason.
- Wrong output shape: state the output contract.
- Omitted piece: add a template slot.
- Wrong move under a condition: write an EARS-style observable clause (`When <event>, ...`, `While <state>, ...`, `If <fault>, ...`) with one atomic action (without forcing stiff `shall` everywhere).

## The tests

Apply these to every file a model reads: entry, references, routes, capabilities, and model-read templates.

1. **The core test.** Would a capable model do this without being told? If yes, cut; keep a line only when you can name the different action taken without it.
2. **Start from one sentence.** Write one literal sentence naming the actor, condition, or action (never a slogan); add a clause only for a named wrong action it prevents. Self-evident lists are explanation, not rules.
3. **Keep the why behind a non-obvious goal.** A reason extends a rule to unforeseen cases; stripping it is under-writing, not leanness.
4. **Write what survives as a goal.** State intent and let the model choose the path; script exact steps only where a wrong move costs something.
5. **Number only true sequences.** Numbering forces order; number dependent steps, bullet independent ones, and fold coupled steps into one short goal sentence.
6. **Carve by relevance, not size.** Entry text is paid every run, references only when loaded. Keep a routing map in the entry, carve branch-only prose into standalone one-level-deep references (the entry can leave context), and leave small branches inline. Whenever a prompt points to another skill file, instruct the model to load and read it in full rather than using casual "see" or "check" pointers that invite skimming. Budget single-run load, not total size.
7. **Close every step on a verifiable condition.** Endings like "when ready" let models stop early; name what must be verifiable on disk or in context across everything touched.
8. **Keep an example only when it fixes a shape.** Prefer a format line over a worked artifact and omit general-knowledge samples (like a bug report). Delete an example and test the rule alone on a fresh model: keep only the smallest fragment fixing a divergence no extra clause prevents, or point to real project instances once created.
9. **One topic per paragraph.** Paragraphs and headings scope rules; separate distinct topics, give each decision its own sentence, bullet enumerations, and write conditionals as cases.
10. **State the mechanism plainly.** Name concrete actors, conditions, and operations in standard terms instead of LLM slop, coined jargon, gratuitous metaphors, or hollow aphorisms.

## Explain the why, not the MUST

ALL-CAPS `MUST`, `ALWAYS`, and `NEVER` patch symptoms without teaching judgment; state the prevented failure once so the rule reaches unforeseen cases.

State what to do rather than what to avoid, because describing wrong behavior primes it. Keep a prohibition only when no positive form says the same thing, beside the right action.

## Plain words and literal mechanisms

Use standard terms (`idempotent`, `execution plan`, `dry run`) over coined jargon or invented frameworks; keep the user's domain terms consistent.

Replace gratuitous metaphors (`spine`, `DNA`, `load-bearing`, `north star`, `landscape`) and slop (hype adjectives, slogan bullets, repeated "X, not Y" contrasts) with literal actors, conditions, and actions. Dead technical terms (`tree`, `branch`, `pipeline`) and one character reference in an agent's `identity` stay.

Apply pragmatic ASD-STE100 clarity: active voice with a named actor, direct verbs, concrete bounds instead of vague qualifiers (`appropriately`, `as needed`, `etc.`), and repeated nouns where pronouns blur.

Specify EARS (`WHEN`/`WHILE`/`IF ... THEN`/`WHERE` + atomic `shall`) and pragmatic ASD-STE100 only as output contracts for technical specs, tickets, invariants, or policies — never for narrative, persuasive, creative, or coaching outputs.

## The description is the trigger

Paid on every session, `description` is all the model sees when deciding to load the skill. Write two parts: one concise third-person sentence summarizing what the skill does, then `Use when the user says 'phrase' or 'phrase'.` with quoted user phrases.

`Use when` rules:

- Default to explicit user phrases; use ambient context ("when code imports the anthropic SDK") only when the skill must fire unasked.
- Use concrete anchors (file types, tools, artifacts) over adjectives.
- One phrase per distinct situation; collapse duplicate wordings.
- Name the user's problem rather than a tool's symptom, unless the skill is about that tool.
- Add `Not for ...` naming a sibling skill only when an eval or known collision shows misrouting.

An agent's `Use when` opens with addressing it by name, then lists phrases for every internal capability (invoked skills trigger themselves). Keep the opening summary to one concise sentence; let the capability phrase list grow as needed.

1024 characters is a validator ceiling, never a target. Keep all "when to use" text here (none in the body) and omit procedure so the model reads the skill rather than improvising. For slash-command-only skills, set `disable-model-invocation: true` where honoured and use a one-line human description.

## Who reads this

Write for a stateless reader seeing only the current file and lookups. State current truth; cut meta-explanation, change-history residue ("replaces X", "no longer Y", "supersedes older Z"), and restated facts, fixing stale sibling docs in place rather than adding override caveats.

State each point once in its owning file. Leave inspectable facts (file contents, command help, flags) in the environment.

## Two-version comparison and the bare model

Compare against a ~5-line minimal version (role, outcome, consumer, failure-backed rules) on the same input:

| Outcome | Action |
| --- | --- |
| Small wins | Structure hurt output; cut it. |
| Tie | Keep only justified lines. |
| Small rougher, recovers in 1–2 turns | Convenience only; keep and note why. |
| Small stays materially worse | Keep structure for now. |

Cheaper signals: five runs on one input (identical = over-determined, scattered = under-specified); varied inputs producing alike outputs (template overrides input); fixed step order across varied inputs (over-scripted). When a skill stops beating the bare model, retire it.

## Prose, shell, and scripts

Escalate from prose to code only when the lower rung measurably fails:

1. **Goal-only prose.** For routine reads, searches, or repo commands, state the goal only; never tell models to "use bash", since capable models pick native tools or shell themselves.
2. **Inline one-line shell command.** Put exact CLI flags directly in prose (`git diff --stat <base>...HEAD`, `gh pr view --json ...`, `rg`, `jq`, as in `shapes/plain-skill/assets/sample-skill/SKILL.md`) when exact syntax prevents drift or wasted turns.
3. **Bundled PEP 723 Python script (`scripts/`).** Bundle a script only for exact machine transforms (TOML, YAML, JSON, Jinja), strict cross-machine/CI contracts, large-scale fan-out, or observed repeated non-trivial helper code — never thin CLI wrappers or brittle regexes over semi-structured prose.
