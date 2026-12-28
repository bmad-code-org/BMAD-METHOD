# Setting up the store

`uv run "{project-root}/_bmad/method/scripts/read_store.py" --starters` lists the defaults. For the same store, workspace settings override the starter and `{project-root}/_bmad/custom/ticketing-store-config.toml` overrides individual keys. Switching stores skips the workspace connection. The default is `repo`.

{{ workflow.store_before }}

Use `bmad-customize` to confirm and save changes to the shared connection for Sofia and Amelia.

1. **Choose.** Check existing settings and ticket bindings before switching destinations. Use a starter or the team's own config. Set the `[tickets]` store and destination so `read_store.py` can resolve its operations. For local status and assignment, select `repo` and remove obsolete connection settings.
2. **Connect.** Offer the store's `setup`. Confirm the account, destination, available operations, relationship inputs, hierarchy and actual workflow. Prefer a native review state. Agree on any shared state and explain what the tracker cannot distinguish.
3. **Configure.** Save only differences in types, statuses, fields, access or `[verbs]`. Include review signals in `query` and required approvals in `write`. Each override replaces the whole verb, so preserve the commands the team uses. A store without a starter needs its full config.
4. **Verify.** Read the resolved config and query the intended scope. Offer a disposable test with permission for writes. Read back parent, content, assignment, both ends of a dependency, and the mapped transitions and resolutions. Give the user the links and identify any unverified operations. A successful read proves only read access.

Return to the user's task. For Sofia's publication timing, templates or board rules, offer `bmad-customize`.

{{ workflow.store_after }}
