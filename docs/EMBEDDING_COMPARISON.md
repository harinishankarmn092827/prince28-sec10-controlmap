# Day 12: Real Embedding Model Comparison

## Objective

Compare two real embedding models using the same three sample texts.

## Results

| Metric | gemini-embedding-001 | gemini-embedding-2 |
|---|---:|---:|
| Status | Success | Success |
| Sample texts | 3 | 3 |
| Dimensions | 768 | 768 |
| Elapsed seconds | 21.54 | 26.95 |
| Similarity: assets vs access | 0.5760 | 0.7095 |
| Similarity: assets vs monitoring | 0.5437 | 0.6653 |

## Interpretation

Both models successfully generated valid 768-dimensional embeddings.
The measured execution times and cosine similarities are recorded above.

These three sample texts provide a smoke comparison, not a statistically
robust model-quality benchmark. Similarity scores alone do not establish
which model provides better retrieval quality.

## Cache Verification

The embedding script was run twice using the same three structure chunks.

First run:
- Chunks selected: 3
- Cache hits: 2
- New cache rows: 1

Second run:
- Chunks selected: 3
- Cache hits: 3
- Unique texts requiring embeddings: 0
- New cache rows: 0
- Cache rows before: 33
- Cache rows after: 33

The second run reused all three cached embeddings without adding new rows.

## Scope and Limitations

Only three sample texts were used for the real-model comparison.
Only three selected chunks were used for cache verification.
The full corpus was not embedded.
