# High-risk checks

Use only the checks that fit the change and the proposed next action. For each material risk, name the baseline, assertion, and evidence. Before a rollout, identify the monitor or invariant, observation window, and stop condition from the release plan or ask the owner to confirm them. If required proof is absent, mark No regressions UNKNOWN; if evidence shows harm or incompatibility, mark it FAIL. Never use unrelated green CI instead.

## Database and data changes

- Check old app/new schema and new app/pre-migration schema where either can occur. Include workers, readers, writers, consumers and rollback versions. Prove when migrations and backfills run from the actual release hooks, not the order the files appear in the PR.
- Establish whether the operation is destructive or blocking for the actual engine and table size. Check lock/rewrite risk, timeouts, retry/resume behavior, and concurrent writes. Require relevant CI or rehearsal evidence with a representative engine, data shape and scale for material risks. A tiny local DB is not a lock or duration rehearsal.
- Compare row counts and relevant invariants (nulls, defaults, uniqueness, orphans, old/new value parity) as applicable. Before a deployment that requires a prior backfill, verify success and data invariants in the target environment; do not infer them from a Job's existence.
- A common safe ordering is expand schema → deploy compatible readers/writers → backfill and verify → switch traffic/read path → contract after old callers and rollback needs are gone. Derive the real sequence and its prerequisites; not every change uses these steps. For irreversible steps, require an explicit forward-fix or recovery plan.

## UI flow and experiment releases

- Compare the existing and new journey on an appropriate baseline and the candidate revision. Exercise affected high-value paths, key roles and entry points, and relevant mobile/desktop breakpoints. Include alternate and failure states that the diff can affect, such as refresh/back navigation, retry, permissions, or validation.
- For gated changes, exercise off/control/ineligible and on/treatment paths. Verify stable assignment where expected, correct exposure timing, and no treatment-only network calls, writes, jobs, analytics, or side effects leaking to control. Check what a missing or unavailable flag does and what the kill switch can and cannot undo.
- Capture traceable assertions, test runs, or safe preview artifacts. Screenshots do not prove submit/navigation behavior. Confirm that downstream payloads and conversion/exposure events retain their contracts where affected.
- Before a ramp or release closeout, verify the rollout is running the assessed revision. Compare the affected cohort with control or a comparable pre-release baseline, including volume and observation window. Lack of traffic or an unexercised path is UNKNOWN, not green.

## Other high-blast-radius contracts

- For API, event, or shared config changes, check old/new provider and consumer combinations that can actually coexist. Check queued/in-flight work, retries, version skew, config propagation, and whether reverting the producer leaves data or messages that old consumers cannot read.
