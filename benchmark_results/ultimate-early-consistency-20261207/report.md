# Ultimate V2 early-exit review

The primary outcome is mean WAI score. Secondary outcomes are exits by hands 15, 30 and 60, median WAI score, wins and top-four finishes. Every comparison uses replacement seating, where V2 and each candidate take the same starting seat in separate games against the same field with the same deal seed. Each field starts across two tables with 12 entrants, 1,800 starting chips, 3/6 blinds and the 30-point placement bonus. The comparison runs seed both the `RNG` and `_RNG` NumPy generators exposed by opponents, plus the shared Python random generator.

## Early hand audit

The 24 exploration replays contained four V2 busts by hand 30. Two ended in flop raises, one in a preflop call and one in a turn call. The replays informed candidate design. The tables below use separate, consistently seeded matches.

- V2 committed 1,407 chips with K♥T♥ preflop facing a shove. [Hand 13, frame 7](replay-examples/0-66972293-0-V2.json.gz)
- V2 put the last 591 chips in on the turn with K♣9♠ against A♥K♠. The preceding bets and raises had already built a pot of more than 6,000 chips. [Hand 18, frame 16](replay-examples/0-66972297-5-V2.json.gz)
- V2 reraised all-in with top pair on Q♠ T♥ 3♦ facing A♥A♦. [Hand 22, frame 13](replay-examples/1-66972296-2-V2.json.gz)
- V2 reraised with a king on K♣ 7♥ 7♣ facing a seven. [Hand 1, frame 15](replay-examples/1-66972298-5-V2.json.gz)

## Alternatives

The call guard demands a larger estimated edge on early calls with high stack exposure. The raise guard demands a larger edge to raise under similar exposure and can pick a smaller raise when the model supports it. The combined guard uses both. The narrower raise guard applies the combined rule, with the raise check limited to streets with at least two prior raises.

The standalone range-review candidate keeps V2’s decisions and revisits certain large preflop calls through hand 30. The hero must have at least 25 BB left and face a call of at least 12 BB and 30% of the remaining stack. The review favors stronger combinations inside each of the model’s preflop hand classes while preserving each class’s total weight. That second estimate can turn a call into a fold. It shares the 0.65-second decision budget and requires at least 192 completed simulations.

The standalone candidate passed all 1,000 WAI score states from an isolated directory. Focused checks verified the bet-size and hand-number gates, deadline fallback and preservation of the preflop hand-class weights.

## Matched tournament results

The score is the native WAI score. The pooled comparison combines the two standalone export runs on 48 fresh sets of seats and deals.

### Seeded guard comparison

| Bot | Games | Busts by 15 | Busts by 30 | Busts by 60 | Wins | Mean WAI | Median WAI | Score SD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ultimate V2 | 28 | 5 | 11 | 15 | 4 | 7,174.0 | 3,948.5 | 7,227.9 |
| Call guard | 28 | 5 | 11 | 15 | 4 | 6,987.7 | 3,556.5 | 7,081.4 |
| Raise guard | 28 | 5 | 11 | 15 | 1 | 6,277.7 | 3,948.5 | 5,678.2 |
| Combined guard | 28 | 5 | 10 | 15 | 2 | 6,358.0 | 3,556.5 | 6,031.6 |
| Narrower raise guard | 28 | 5 | 11 | 15 | 2 | 6,449.5 | 3,556.5 | 6,142.4 |

### First export comparison

| Bot | Games | Busts by 15 | Busts by 30 | Busts by 60 | Wins | Mean WAI | Median WAI | Score SD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ultimate V2 | 24 | 4 | 10 | 12 | 5 | 8,883.8 | 6,570.0 | 7,738.4 |
| Call guard export | 24 | 3 | 8 | 14 | 4 | 7,378.0 | 3,604.0 | 7,244.2 |
| Preflop range-review export | 24 | 2 | 7 | 13 | 5 | 8,100.3 | 3,573.0 | 7,805.7 |

### Fresh confirmation

| Bot | Games | Busts by 15 | Busts by 30 | Busts by 60 | Wins | Mean WAI | Median WAI | Score SD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ultimate V2 | 24 | 5 | 9 | 15 | 4 | 7,447.7 | 3,751.5 | 7,302.5 |
| Preflop range-review export | 24 | 5 | 8 | 14 | 5 | 8,138.4 | 3,898.5 | 7,819.2 |

### Pooled standalone results

| Bot | Games | Busts by 15 | Busts by 30 | Busts by 60 | Wins | Mean WAI | Median WAI | Score SD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ultimate V2 | 48 | 9 | 19 | 27 | 9 | 8,165.7 | 3,925.5 | 7,478.4 |
| Preflop range-review export | 48 | 7 | 15 | 27 | 10 | 8,119.4 | 3,846.0 | 7,728.9 |

The range-review export recorded four fewer eliminations by hand 30 across 48 matched games. Its average WAI score was almost level with V2, while its median was lower and its score spread was wider. By hand 60 their elimination counts were equal. The paired 95% interval for mean score difference, resampling deal seeds within each field, was −872 to +911 WAI points. Four distinct deal seeds changed the hand-30 outcome, all in favor of the variant. An exact two-sided sign test on those four changes gives p = 0.125. For score maximization, the original V2 remains the default choice. The range-review file is an alternative for prioritizing early survival.

[Per-tournament results](matches.jsonl)
