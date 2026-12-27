---
title: "BMad Eval"
when: "Choose a test, plan coverage or review behavior"
tags: [evals, ghostevals, single, trigger, matrix, cases, baselines, overrides, benchmarks]
related: [bmad-eval/ghost-evals, bmad-eval/eval-best-practices, bmad-optimize/optimize]
---

# Test a skill, agent, prompt or workflow

Describe what you want to learn. If you ask to “test this,” Eval checks what's already available and helps choose a starting point. You can ask it to add cases and run them in one request. Ask for design only to get reusable definitions without launching trials.

| Technique | Question |
| --- | --- |
| Single Evals | What does one fixed input produce? |
| Ghost Evals | What happens as different people react to the workflow in live sessions? |
| Trigger Evals | Will a skill load alone? Which skill wins across an install? |

Start with a request in chat. Save a `suite.json` for reuse or ask for portable run records for other tools. Replay saved messages to repeat an exact sequence. Use Ghost Evals to let the next message depend on the answer. Compare revisions, models or overrides on matched tasks. Check effective settings before testing behavior.

Saved runs keep the requested suite selection and staging rules. Before upgrading, copy old reports to a private folder outside the installation. Invoke `bmad-customize` to change the destination for future runs. Legacy launcher commands are ignored.

Single and Ghost Evals share a grading rubric. Named scores keep their IDs across exports. Compare by trial ID so different models running the same build remain distinct. Missing required evidence leaves a result unassessed.

Trigger Evals show which skill actually loaded. A confirmed no-match differs from missing evidence. Review traces and scores without rerunning anything. If a serious mistake earned a passing score, compare the grade with your own judgment of that output. For repeated experiments on the source, use `bmad-optimize`.
