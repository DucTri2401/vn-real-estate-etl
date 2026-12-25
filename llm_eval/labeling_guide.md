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
| `?` | unsure | Still undecided after about one minute |

## How to decide

1. **Look at the total price first** (price/m² × area). Errors are easier to see there.
2. **Try the obvious typo.** If adding or removing zeros, or changing the unit, turns a strange price into an ordinary one, it is probably an entry error.
3. **Compare with the reference prices.** Being outside p10–p90 is not enough: by definition about 20% of listings are.
4. **Look for a reason the value could be real**: central district, street-front, large plot, villa. If there is a believable one, choose `0`.
5. If both price and area look wrong, pick the more obvious one and mention the other in the note.

## Fixed rules

- Do not use the numeric thresholds in `src/transform.py`. Judge each listing on its own.
- Only price and area count. If only the length, width, floors or bedrooms look wrong, choose `0` and add a note.
- Prices are asking prices from 2019–2020. Do not compare them with today's prices.
- Do not ask an AI model for the label.
- Finish the dev set first and adjust this guide if needed. Do not change it once test labeling starts.

## Handling uncertainty

`?` listings are left out of the main metrics and their number is reported. A sensitivity check then counts them all as normal, and all as anomalies.

After a few days, 30 test listings are labeled again to measure how consistent the annotator is.

## Known limitations

- There is a single annotator, who is not a real-estate expert.
- The annotator wrote the rule thresholds in an earlier project, so some bias towards them is possible.
- The annotator sees reference prices. Prompt B receives the median from the same table, which may favour prompt B over prompt A.
