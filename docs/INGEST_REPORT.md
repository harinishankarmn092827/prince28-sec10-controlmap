# ControlMap Ingestion Report

<!-- generated:start -->
## Ingestion Summary

- **Documents OK:** 17
- **Documents Failed:** 1
- **Pages Processed:** 1,936
- **Tokens of Text:** 3,104,380
- **Duration (minutes):** 3.8
- **Dead-Letter Items:** 1
<!-- generated:end -->

## What I learnt

1. The background worker queue decouples document ingestion from the HTTP API, allowing clients to receive immediate 202 responses while heavy document parsing runs asynchronously.
2. Handling worker crashes gracefully requires visibility timeouts and idempotent document storage keyed by content SHA256 hashes so that resumed tasks do not duplicate database records.
3. Managing rate limits and exponential backoff protects downstream LLM endpoints while maintaining consistent throughput during large batch ingestions.
