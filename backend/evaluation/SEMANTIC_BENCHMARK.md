# Local bilingual semantic skill benchmark

Run from backend after deliberately provisioning both pinned models into the local
Hugging Face cache: `HF_HUB_OFFLINE=1 python -m evaluation.benchmark_semantic`.
The models are never sent a resume over a network. Runtime uses the pinned E5-small
revision and only accepts explicit action-oriented evidence for six broad concepts.
No model similarity is exposed as a probability.

Synthetic development set: 10 descriptions (6 positive, 4 negative).
Synthetic held-out comparison: 18 descriptions (12 positive, 6 negative).
These hand-authored examples are a smoke evaluation, not representative CV data.

| Model | Threshold | Margin | Dev P / R / F1 | Held-out P / R / F1 | Warm batch |
|---|---:|---:|---|---|---:|
| multilingual MiniLM-L12-v2 | 0.70 | 0.10 | 1.00 / 0.83 / 0.91 | 1.00 / 0.67 / 0.80 | 0.314 s |
| multilingual E5-small | 0.90 | 0.04 | 1.00 / 0.83 / 0.91 | 1.00 / 0.75 / 0.86 | 0.384 s |

CPU-only local Python 3.12, two compute threads. E5-small had 9 true
positives, no false positives and 3 false negatives in this small comparison.
The result justifies an initial conservative threshold, not a general guarantee.
Expand the independently labeled corpus before relaxing thresholds or extending
the taxonomy. Negations and speculative language are filtered by runtime rules.
