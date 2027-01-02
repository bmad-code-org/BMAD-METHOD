---
title: "BMad Eval"
when: "Choose a test, plan coverage or review behavior"
tags: [evals, ghostevals, single, trigger, matrix, cases, baselines, overrides, benchmarks]
related: [bmad-eval/ghost-evals, bmad-eval/eval-best-practices, bmad-optimize/optimize]
---

# Test a skill, agent, prompt or workflow

Keep login files and secret values out of trials and evidence. Use authorized host authentication.

Describe what you want to learn. If you ask to “test this,” Eval checks what's already available and helps choose a starting point. You can ask it to add cases and run them in one request. Ask for design only to get reusable definitions without launching trials.

| Technique | Question |
| --- | --- |
| Single Evals | What does one fixed input produce? |
| Ghost Evals | What happens as different people react to the workflow in live sessions? |
| Trigger Evals | Will a skill load alone? Which skill wins across an install? |

Start with a request in chat. Save a `suite.json` for reuse or ask for portable run records for other tools. Replay saved messages to repeat an exact sequence. Use Ghost Evals to let the next message depend on the answer. Compare revisions, models or overrides on matched tasks. Check effective settings before testing behavior.

Eval can switch models within the scope you've authorized. It asks before sending private inputs or evidence to a provider outside that scope.

Before upgrading, finish pending CLI runs with the original runner and inputs. Copy old reports to a private folder outside the installation. Eval can review those reports but cannot resume the old jobs. Invoke `bmad-customize` to change the destination for future runs.

Single and Ghost Evals share a grading rubric. Give criteria distinct names like `accuracy`. Eval reserves numbered IDs such as `rubric-2` and `check-1`. Missing required evidence leaves a result unassessed.

For portable runs, one coordinator collects results from parallel trials. Before taking over, verify the previous writer has stopped and reconcile the latest results with the trial evidence. Grade the saved snapshot.

Trigger Evals show which skill actually loaded. A confirmed no-match differs from missing evidence. Review traces and scores without rerunning anything. If a serious mistake earned a passing score, compare the grade with your own judgment of that output. For repeated experiments on the source, use `bmad-optimize`.
