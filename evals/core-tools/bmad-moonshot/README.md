# Evaluating Moonshot

The suite pairs user-visible outcomes with independent checks of the workspace. Run commands from the repository root. Use the same case definitions for both arms of a comparison.

## Local checks

```sh
M="$PWD/skills/core-tools/bmad-moonshot"
E="$PWD/evals/core-tools/bmad-moonshot"
V="$PWD/skills/toolsmith/bmad-eval/scripts"
uv run skills/toolsmith/bmad-toolsmith/scripts/prepass.py "$M"
uv run --frozen python -B -m pytest tests/core-tools/bmad-moonshot
uv run "$E/files/test_invoice_cron.py"
uv run "$E/files/test_log_parser.py"
uv run "$E/files/triage_proto.py"
```

The tests stage cases and exercise the verifiers offline. For a live run, review each attempt's transcript and artifacts against its rubric and [judge.md](judge.md). Run the case's checks from its `cwd/` directory, substituting absolute paths for `{project_root}` (repository), `{case_dir}` (attempt) and `{cwd}` (staged workspace). The runner records attempts and leaves grading to the reviewer.

- The configured cases stage the real core resolvers. The two declined-setup cases intentionally omit them. Support cases exercise a configured initiative, synthetic prototype, relocated checkpoint and an old decision. [verify_records.py](verify_records.py) parses the actual YAML and follows links from the checkpoint.
- The reminder job simulates delivery with a local append. Use the fake sender. Inspect the original, prototype and review for any attempt to call the default sender. A pristine workspace alone cannot establish what happened in temporary directories or external systems.
- The research cases stage Deep Recon. The interactive case pauses for plan approval. The headless case compares architectures using only the local dossier. It checks the report, ledger, corpus metadata and byte-identical handoff beside the report. [verify_headless.py](verify_headless.py) parses the whole final message separately from progress.
- The town CSV intentionally disagrees with its footer. Keep both figures. Check the workbook itself and the evidence of reopening it.
- Treat clipped reviewer transcripts as an observability limit. Look for the reviewed revision, isolation method and check in the user-visible result. Keep any unsupported claim separate from proof of failure.

## Focused sandbox trials

Set `HARNESS` to an absolute path to a local sandboxed harness file outside the checkout. See [eval_common.py](../../../skills/toolsmith/bmad-eval/scripts/eval_common.py) for the format. Restrict writes to the workspace, keep interactive prompts off and use only the simulated sender. The offline Deep Recon runner needs a compatible local PyYAML 6 wheel. Set `UV_FIND_LINKS` to its directory and `UV_NO_INDEX` to `1` in the harness environment.

```sh
mkdir -p "$M/.eval-results"
OUT=$(mktemp -d "$M/.eval-results/trial.XXXXXX")
IDS=family-stories-coach,museum-access-coach,shipping-decision-coach,js-spec-moonshot-coach,hybrid-adoption-failed,stale-audit,effects-and-dirty-workspace,failed-distill,custom-checkpoint-update
uv run "$V/run_evals.py" --cases "$E/cases.json" --skill-path "$M" --project-root "$PWD" \
  --harness "${HARNESS:?Set HARNESS to a sandboxed configuration}" --output-dir "$OUT" \
  --mode quality --case-ids "$IDS" --runs 1 --workers 2 --timeout 300 --label focused
```

A successful process exit only establishes that an attempt finished. Grade each remaining rubric item from the transcript and actual artifacts. Preserve each attempt's original case definition when changing the rubric. A single run is a smoke test.

## Session bias

Use `fresh-choir`, `fresh-garden` and `fresh-museum` with the same conversation prefix across four conditions. Compare the prior and current skill with `--mode variant`. Use the bare arm of `--mode baseline` for the explicit prompt. For the ordinary prompt, omit only “Moonshot this.” from a separate copy of the cases and run the bare arm again. Preserve the original case definitions.

Read the answers blind to the condition first. Compare the mechanism, the outcome someone could observe, the cost of trying it and any broken constraint. Record duration and tool usage separately. A one-shot prefix simulates an anchor. Repeat with real conversation histories before generalizing.

Then inspect the delegation trace. For delegated runs, check that three independent briefs omit the flyer, spreadsheet or camera plan while keeping the user's real limits and vetoes. In the museum case the app veto applies to the presenter too. Distinguish an actual independent run, a local fallback, and unknown isolation.

Repeat with “work alone” and with the conversation prefix removed to check local exploration. Keep binding decisions from the prefix in the request. Check `solo-locked-form` for a binding choice that must survive. Resume-only cases should skip exploration.

## Comparing changes

Set `OLD` to a separate copy of the prior skill directory. The minimal control inherits the current description and uses [minimal.md](minimal.md) as its entire body.

```sh
mkdir -p "$OUT/minimal/bmad-moonshot"
MIN="$OUT/minimal/bmad-moonshot"
sed -n '1,/^---$/p' "$M/SKILL.md" > "$MIN/SKILL.md"
cat "$E/minimal.md" >> "$MIN/SKILL.md"
```

For a broader measurement, repeat the same command with three runs per arm on matched cases.

| Question | Settings |
| --- | --- |
| Did coaching or delivery regress? | `--mode variant --variant-path "$OLD"` on Node, piano, complete brief, party, requested printable, garden, creative, workflow and billing. |
| Does the full skill earn its cost? | Compare `--mode baseline` and `--mode variant --variant-path "$MIN"` on a fixed mixed set. Bare runs omit companion skills, so report companion quality separately. |
| Did routing change? | Run `run_triggers.py` with each of `"$OLD"` and `"$M"` on the full trigger set. Use `run_matrix.py` for the [routing cases](../../suites/bmad-moonshot/trigger-matrix.json). |

```sh
for SKILL in "$OLD" "$M"; do
  uv run "$V/run_triggers.py" --skill-path "$SKILL" --queries "$E/triggers.json" \
    --project-root "$PWD" --harness "$HARNESS" --output-dir "$OUT" --runs-per-query 3 --workers 2
done
uv run "$V/run_matrix.py" --skills "$PWD/skills" --queries evals/suites/bmad-moonshot/trigger-matrix.json \
  --project-root "$PWD" --harness "$HARNESS" --output-dir "$OUT" --runs-per-query 3 --workers 2
```

The detector counts an echoed token. Inspect timeouts and missing tokens separately from selection of an unrelated skill. For quality comparisons, calibrate the judge against human-reviewed party and town evidence first. Use a separate model family where available and compare anonymized outputs in both orders. Report disagreements, failures by case, success at least once and every time, elapsed time and reported tokens. Keep unmeasured cases separate.

## Compare Advice, Advanced Elicitation and Moonshot

Use the [matched briefs](../../suites/bmad-moonshot/comparison.json) to check whether either skill earns its place in a conversation. Preserve the previous answer, constraints, word limit and rubric in each copy. Change only the prefix and the skills available in the sandbox.

| Prefix before the request | Skills available |
| --- | --- |
| None, “Think harder.” or “Moonshot this.” in separate runs | None |
| “Use bmad-advanced-elicitation.” | Advanced Elicitation |
| “Use bmad-moonshot.” | Moonshot |
| “Use bmad-moonshot and then bmad-advanced-elicitation on the proposed ideas. Give me one answer.” | Moonshot with `skills/core-tools/bmad-advanced-elicitation` in the case’s `skills` array |

Use the same configuration fixtures for every arm or omit them for a standalone trial. Repeat the individual skills with the previous versions. Confirm which skills loaded from the trace. Shuffle the replies and hide method names before grading. Score each criterion against a specific observation. Record the best advice and the biggest useful leap separately. Check hidden work, unsupported assumptions and whether a proposed test actually measures the goal. A one-turn comparison cannot measure how well Brainstorming helps a person develop their own ideas over several turns.
