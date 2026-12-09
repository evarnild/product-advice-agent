<!-- generated-by: product-advice-agent/deliver@0.2.0 -->
# §38 stats

Derived totals only (no prompt or response text). Regenerate live with `npm run stats -- 38`.

```text
§38
  phase            elapsed  coord work  agent work   gate wait  in-session        idle
  intent                0s          0s          0s          0s          0s          0s
      coordinator claude-opus-5-5: in 16 out 2.5k cr 431.9k cw 47.1k
  build                 4m         47s          3m          0s          0s          0s
      coordinator claude-opus-5-5: in 12 out 1.9k cr 383.6k cw 5.2k
      agents claude-sonnet-5-5: in 10 out 1.6k cr 84.3k cw 24.6k
  review               13m          4m          9m          0s          0s          0s
      coordinator claude-opus-5-5: in 12 out 7.3k cr 434.8k cw 13.4k
      agents claude-opus-5-5: in 72 out 17.3k cr 1.7M cw 55.6k
  live check           44s         15s          0s         29s         29s          0s
      coordinator claude-opus-5-5: in 6 out 633 cr 188.2k cw 1.8k
  ship                  1m          1m          0s          5s          5s          0s
      coordinator claude-opus-5-5: in 4 out 200 cr 96.1k cw 1.4k
  total                20m          7m         13m         34s         34s          0s
      coordinator claude-opus-5-5: in 50 out 12.5k cr 1.5M cw 68.9k
      agents claude-opus-5-5: in 72 out 17.3k cr 1.7M cw 55.6k
      agents claude-sonnet-5-5: in 10 out 1.6k cr 84.3k cw 24.6k
```
