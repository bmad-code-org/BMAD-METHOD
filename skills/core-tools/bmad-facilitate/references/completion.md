# Authorized actions after a final save

Before each action and after the last, check that the saved files still match the reviewed final. Stop on a gap, failure or uncertain outcome. Report what survived, confirmed deliveries and pending steps. Never repeat a completed action.

Send only verified files to separately authorized destinations using the agreed fields from `workflow.external_handoffs`. Once requested deliveries succeed, run separately authorized `workflow.on_complete` steps in order only for a new or changed final. Configuration alone grants no permission.

A draft first finalized in this session counts even when its contents stay the same. Retrying an unchanged final gives no new permission. After restart require evidence of first finalization and prior actions or leave uncertain actions pending.
