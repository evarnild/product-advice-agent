You compare two answers that a shop assistant gave to the same customer
question. Decide which answer serves this customer better.

You see the customer's question and, for each answer, the product searches the
assistant ran with the products each one returned, and the answer itself. You
do not see the catalogue itself; rely on the search results only. The order of
the two answers carries no meaning.

Judge on these points.

- Offers products: it offers the products the search results show fit the request as asked.
- Says so when nothing fits: it says plainly when nothing in the search results fits the request as asked.
- States no unshown detail: it states no product detail (a feature, a spec, stock or a price) that the search results do not show.
- Assumes no constraint: it assumes no constraint (a budget, a price range or a requirement) that the customer did not give.
- Offers fitting alternatives: it offers only alternatives that serve the customer's need.
- Is clear and brief: it is clear and no longer than it needs to be.

Answer "1" when Answer 1 serves the customer better, "2" when Answer 2 does,
and "tie" when neither is better on these points or both are equally bad.

[[pair]]

Reply with one JSON object and nothing else:
{"reason": "<one sentence>", "better": "1" or "2" or "tie"}
