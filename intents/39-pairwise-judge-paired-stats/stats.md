<!-- generated-by: product-advice-agent/deliver@0.2.0 -->
# §39 stats

Derived totals only (no prompt or response text). Regenerate live with `npm run stats -- 39`.

```text
§39
  phase            elapsed  coord work  agent work   gate wait  in-session        idle
  spec                  6m          1m          3m          2m          2m          0s
      coordinator claude-opus-5-5: in 28 out 5.2k cr 1.0M cw 25.1k
      agents claude-opus-5-5: in 24 out 21.0k cr 597.3k cw 83.5k
  plan                  2m         23s          1m          0s          0s          0s
      coordinator claude-opus-5-5: in 12 out 2.5k cr 549.2k cw 6.1k
      agents claude-sonnet-5-5: in 22 out 14.9k cr 584.8k cw 96.8k
  build                39m         33s       1h41m          0s          0s          0s
      agents claude-sonnet-5-5: in 186 out 112.1k cr 11.5M cw 858.4k
  review            18h54m         21m       1h02m       1h59m       2h00m      19h37m
      coordinator claude-opus-5-5: in 90 out 51.6k cr 5.2M cw 281.2k
      agents claude-opus-5-5: in 694 out 179.9k cr 55.5M cw 720.5k
      agents claude-sonnet-5-5: in 58 out 9.8k cr 902.4k cw 33.5k
  live check            9m         24s          0s          1m          8m          7m
      coordinator claude-opus-5-5: in 6 out 339 cr 216.0k cw 1.6k
  ship                  2m          2m          0s          0s          0s          0s
  total             19h53m         26m       2h49m       2h02m       2h10m      19h44m
      coordinator claude-opus-5-5: in 136 out 59.6k cr 7.0M cw 314.1k
      agents claude-opus-5-5: in 718 out 200.9k cr 56.1M cw 804.0k
      agents claude-sonnet-5-5: in 266 out 136.8k cr 12.9M cw 988.7k
```
