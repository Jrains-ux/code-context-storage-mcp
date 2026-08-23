# Threshold Policy

Thresholds are versioned configuration. `accuracy` equals correctly answered
cases divided by evaluated cases. `recall` equals matched expected items divided
by expected items. `freshness` equals results bound to the requested target
commit divided by evaluated cases. `latency_ms` is per-case elapsed milliseconds.
`token_cost` is recorded only when the client exposes input and output counts.

If token counts are unavailable, the result status is `degraded` and the cost
metric is omitted.
