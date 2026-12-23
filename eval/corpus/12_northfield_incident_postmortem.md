# Northfield Incident Postmortem: November 2025

On 14 November 2025 the Northfield pipeline lost telemetry for 42 minutes. A
configuration change disabled a retry policy, so failed messages were dropped
instead of queued. The team detected the gap from an alert on aggregate counts.

The postmortem reviews the timeline, the root cause, and corrective actions.
Actions include adding a canary check for the retry policy, a synthetic
heartbeat, and a runbook update. Lessons emphasise that configuration changes
need automated verification.

The incident is tracked under internal ticket INC-2025-114. A follow-up review
is scheduled for the next reliability review.
