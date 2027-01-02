# M13: finite bid-history counterfactual audit

**Scope: exact synthetic behavioral benchmark.** This is an additive research
software diagnostic, not a replacement mechanism, a general auction theorem,
a live-market analysis, a claim of originality, or an amendment to the
historical M9--M12 results or the manuscript.

## Model and comparison

Two bidders have values 1 and v, bids {0,v,1} and {0,v}, respectively. A fair
tie has expected conditional payoffs, and the winner pays
second + alpha*(top-second), alpha in {0,1/2,1}. The public state contains
the last two realized ordered bid pairs. Both participants choose
simultaneously using their fixed history-dependent conditional policy;
neither sees the current opponent bid before deciding. The state tracks
bids, not realized tie winners. Six frozen behavioral policy families use
lagged best responses, previous bids and fixed rational mixing. There
is no private information, real money, bidder learning-cost model,
asymptotic equilibrium or stochastic sample-based inference.

For each role, the audit compares cumulative expected utility under its
baseline policy with three distinct unilateral comparators against the
same opponent policy:

1. **Frozen-history external comparator:** best constant action evaluated
   on the baseline state distribution.
2. **Counterfactual constant policy:** best constant bid with the history
   recomputed from the initial state.
3. **Dynamic best response:** best admissible state/time-dependent policy
   with histories recomputed and maximization outside the opponent-action
   expectation.

Only the third is mechanically at least the baseline and the recomputed
constant comparator, given the finite specified model. The frozen-history
external gap need not bound actual unilateral exploitability. This
distinction is established in prior policy-regret work and is not claimed
as a new general result. See [Arora, Dekel, Tewari (2012)](https://arxiv.org/abs/1206.6400),
[Weed, Perchet, Rigollet (2016)](https://proceedings.mlr.press/v49/weed16.html),
and [Strategically-Robust Learning Algorithms for Bidding in First-Price Auctions](https://arxiv.org/abs/2402.07363).

## Frozen evidence

The following are exact archived totals from the prospectively fixed
development (36 cells, 72 roles) and separate held roster (18 cells,
36 roles), not statistical significance or estimated population shares.
Development values 2/7,5/7 and horizons 3,4; held values 3/8,7/8 and
horizon 5; policy families and ordered profiles differ across the two
rosters. All three alpha values are evaluated in each cell. No original
unused mechanism holdout was opened or selected; no M12 cell was tuned.

| Exact role comparison (total expected utility gaps) | Development | Held |
|---|---:|---:|
| Dynamic gap > recomputed constant gap | 14 | 5 |
| Equal dynamic and constant gap | 58 | 31 |
| Dynamic gap > frozen-history external gap | 38 | 16 |
| Equal dynamic and external gap | 28 | 17 |
| Dynamic gap < frozen-history external gap | 6 | 3 |
| External gap = 0, dynamic gap > 0 | 4 | 2 |
| Constant gap <= 0, dynamic gap > 0 | 1 | 0 |

All 17 development controls and 54/54 roster cells passed exact
engineering gates in the original private run. The independent
full-history oracle uses separate rational payoff and policy logic
without memoizing the candidate state DP. It checks the stage payoff
matrix, complete baseline state distribution, constant/dynamic values,
conservation and replay of the generated dynamic witness, rather than
all possible action tie sets or completeness of arbitrary hostile
certificate inputs. All 108 role outputs are retained, including
comparisons where the frozen-history external gap exceeds the dynamic
gap. No mechanism was selected as a winner and no broad robustness,
learning or superiority claim follows. Historical M12's failure to meet
the joint three-floor criterion remains unchanged.

An exact analytic SPA control with v=3/4, three stages, baseline high bid
1 and a low policy that bids v after a positive previous high bid, zero
otherwise, yields baseline utility 3/2, both fixed comparator gaps zero,
and dynamic utility 2 (gap 1/2). The dynamic deviation 1,0,1 illustrates
history dependence; this is not a strategic-equilibrium claim.

Original private receipt SHA256:
- development (198642 bytes): cc9d4f4dfc7923404e6a6e1e2777966b85ee2cea79d14ba21613b0929286a7d9
- held (161266 bytes): b16943b8fa3f9a8e942aa4a85b5651380aa67f82fa89f0c01cc56cd35d7bdc7a

These digests describe the archived original execution only. They do not
assert that receipt bytes are already included in this source tree or
that a later replay must have the same runtime metadata.

## Optional native verification

The three M13 source modules are byte-identical to the original frozen
runner. They use the existing M12 exact stage-payoff matrix helper;
SciPy is imported transitively by that module. Install the existing
optional extras in an isolated environment:

    python -m pip install -e '.[test,m12]'
    python -m unittest discover -s tests_m13 -v

The optional native test runs the 17 synthetic development controls and
checks frozen-source identity, disjoint roster metadata and receipt
write/authority guards. It does not evaluate the held roster, read old
unused holdouts, or overwrite scientific receipts. The default test
suite and original publication-artifact build do not automatically run
M13. A new comparative development run, if separately intended, requires
an explicitly new receipt path and the development authority argument.
No comparative replay is necessary for this integration review.

Original development and held runs used Python 3.12.16, NumPy 2.3.5 and
SciPy 1.17.0; dependency versions and runtime constraints must be reported
for every new test. No software acceptance or publication certification
is implied by this historical evidence note.
