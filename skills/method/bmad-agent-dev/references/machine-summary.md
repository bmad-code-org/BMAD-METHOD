Preserve JSON keys, status values and paths. In `changed_files`, list code and tests (including new files) and modified tracked docs such as `deferred-work.md`. Use repo-relative paths and omit result files.

```json
{
  "result": "<result file path or null>",
  "status": "ready-for-dev | built | blocked",
  "changed_files": ["<repo-relative path>"],
  "blocked_reason": "<reason or null>",
  "unverified_risks": ["<risk or NOT VERIFIED suite>"]
}
```
