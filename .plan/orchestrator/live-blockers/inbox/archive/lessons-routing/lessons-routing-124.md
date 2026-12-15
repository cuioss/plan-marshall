envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-15T15:14:20Z

**Severity:** low (domain-bundle content)
**Bundle:** pm-dev-java-cui (cui-logging)

**Defect.** The `LogMessages` documentation guidance has no rule for reusing an EXISTING `LogRecord` at a new call site. The catalogue's Description column must say when the record is logged, so a new emitting path can leave both the holder's Javadoc and `LogMessages.adoc` stale; the Update Synchronization table covers adding, changing, re-identifying, deleting and re-prefixing a record, but not a new call site of an unchanged one.

**Ground truth at `4c796d0b8`:**
- `marketplace/bundles/pm-dev-java-cui/skills/cui-logging/standards/logmessages-documentation.md:143`, `:149-155` — the Update Synchronization rows; none covers a reused record at a new code path (leaf reading, not re-read by the orchestrator).

**Consumer evidence:** git-document-repository `plan-05-timestamp-leftovers` (PR 136): a new failure path logged the existing `GIT_TIMESTAMP-100`; `GitTimestampLogMessages.java` and `doc/LogMessages.adoc` were declared "unchanged" and both still described the record as "authority could not be reached" until code review fixed them. The plan-marshall outline half (declared footprint omits restating sites) is already `lessons-routing-049` and is not re-filed here.

**Source:** `libraries-iteration-2-010`. Message body in `lessons-routing/inbox/archive/libraries-iteration-2/`.

**Ask:** add a row: when a code path starts emitting an existing `LogRecord`, re-check the record's Description / when-logged text in the holder and in `LogMessages.adoc`, or state why it stays correct.
