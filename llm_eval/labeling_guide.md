# Labeling guide

One annotator labels every listing in the dev and test sets by hand. The rule filter's decision and the sampling stratum stay hidden until labeling is finished.

## Question to answer

> Was the **price** or the **area** of this listing most likely entered wrong, or is it unrealistic for this kind of house in Hanoi in 2020?

| Key | Label | Use when |
| --- | --- | --- |
| `0` | normal | The price and area can plausibly be real, even if expensive or cheap |
| `1` | anomaly: price too low | e.g. the total price would not buy a motorbike |
| `2` | anomaly: price too high | e.g. an alley house priced far above prime street-front houses |
| `3` | anomaly: area wrong | The area is impossible for a house, or clearly contradicts length × width |
| `4` | anomaly: other | Price or area is wrong for another reason (add a note) |
| `?` | unsure | Not leaning either way after about one minute (see the 10-listing question) |

## How to decide

1. **Look at the total price first** (price/m² × area). Errors are easier to see there.
2. **Try the obvious typo.** If adding or removing zeros, or changing the unit, turns a strange price into an ordinary one, it is probably an entry error.
3. **Compare with the reference prices.** Being outside p10–p90 is not enough: by definition about 20% of listings are.
4. **Look for a reason the value could be real**: central district, street-front, large plot, villa. If there is a believable one, choose `0`.
5. **If both price and area look wrong, pick the root cause**: the value that, once corrected, makes the other one reasonable. For example, an area of 1 m² inflates the price per m², so the reason is area (`3 gia`).

### The 10-listing question

For hard cases: *out of 10 listings exactly like this one, how many were entered wrong?*

| Estimate | Choose |
| --- | --- |
| 0–3 | `0` |
| 4–6 | `?` |
| 7–10 | `1`, `2`, `3` or `4` |

Rare or expensive is not the same as wrong.

## Fixed rules

- Do not use the numeric thresholds in `src/transform.py`. Judge each listing on its own.
- Judge the value as written, not the corrected one. If the price needs `x1000`, `x10` or `chia10` to be reasonable, the listing is an anomaly (`1` or `2`), never `0`.
- Only price and area count. If only the length, width, floors or bedrooms look wrong, choose `0` and add a note.
- Length × width within about 20% of the area is a normal difference (rounding, irregular plots). A larger gap is a reason to look closer, not proof that the area is wrong. Choose `3` only if the area itself looks wrong.
- If length and width match the area after converting cm to m, they support the area. The converted size must also be realistic for a house: 0.35 m wide is not.
- A large or small area is not automatically wrong. Compare it with the reference area and the house type.
- One definite error in price or area is enough for an anomaly. `?` means not sure whether there is any error, not being unsure about a second one.
- When the price per m² is very high, check the area first.
- Missing values are not evidence of an error. Legal status is missing in 35% of listings and floors in 56%.
- Prices are asking prices from 2019–2020. Do not compare them with today's prices.
- Do not ask an AI model for the label.
- Finish the dev set first and adjust this guide if needed. Do not change it once test labeling starts.

## Note codes

Written after the key, lower case, without accents, e.g. `1 x1000`. Notes are never shown to the LLM.

| Code | Meaning |
| --- | --- |
| `x1000`, `x100`, `x10` | The price becomes reasonable when multiplied by this factor |
| `chia10`, `chia100` | The price becomes reasonable when divided by this factor |
| `giarac` | Placeholder price, such as 1 đ/m² |
| `gia` | The price also looks wrong, as a result of another error |
| `dientich` | The area is also wrong, independently of the main reason |
| `dairong` | Length × width does not match the area. The key says which side is wrong: `3 dairong` the area, `0 dairong` the length or width |
| `cm` | Length or width was entered in cm |
| `vitri` | Reasonable only in a good location. Use the 10-listing question to choose between `0`, `?` and `2` |
| `phaply` | Legal status affected the judgment |

## Handling uncertainty

`?` listings are left out of the main metrics and their number is reported. A sensitivity check then counts them all as normal, and all as anomalies.

After a few days, 30 test listings are labeled again to measure how consistent the annotator is.

## Revision history

- **First pass (discarded):** the dev set and part of the test set. The annotator's understanding of the rules changed along the way, so early and late labels were not comparable.
- **Final pass:** all listings labeled again from the start with this version of the guide, before any LLM call and before opening the rule filter's output.

## Planned breakdown of results

Decided before any LLM call on the test set. Besides the overall metrics, recall is reported for two groups of anomalies:

- **Clear errors:** area errors, prices that are too low, and prices that are too high with a `chia10` or `chia100` note.
- **Judgment calls:** prices labeled too high without such a note. They look unrealistic, but no specific typo explains them.

Also fixed in advance:

- **Prompt D** is a control for the agent (C). It receives the same kind of reference data in a single call, so C − D shows what the agent loop adds beyond the data itself.
- **Hybrid** asks the LLM only about suspicious listings: flagged by the rules, close to a rule limit, or with length × width far from the area. All others count as normal. Its LLM is the variant with the fewest dev errors, and the cheaper one on a tie.
- **Invalid LLM output** counts as flagged, because it is sent to a person for review.

## Known limitations

- The annotator had already seen the listings from the first pass, and had discussed how to apply the rules to some of them with an AI assistant.
- The rules were refined during the first pass with help from the same assistant. The annotator chose every label.
- There is a single annotator, who is not a real-estate expert.
- The annotator wrote the rule thresholds in an earlier project, so some bias towards them is possible.
- The annotator sees reference prices and areas. Prompts B, C and D receive data from the same source, which may favour them over prompt A and the rules.
