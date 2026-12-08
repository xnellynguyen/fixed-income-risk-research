# Methodology

## Pricing conventions

Let `F` be face dollars per bond unit, `c` the annual coupon rate, `m` payments
per year (`1` or `2`), `T` maturity in years, and `N = m*T` the number of whole
periods. Let `y` be a nominal annual yield compounded `m` times per year.
Rates are decimals. Settlement occurs immediately after a coupon, accrued
interest is zero, and the first remaining payment is one full period away.

For payment index `k`, time `t_k = k/m` and

```text
CF_k = F*c/m + (F if k == N else 0)
PV_k = CF_k * (1 + y/m)^(-k)
P(y) = sum(PV_k)
```

`P` is dollars per bond unit, not price per 100. To obtain price per 100,
multiply by `100/F`. A position with face notional `L` owns `q = L/F` units,
and its signed market value is `q*P`. Coupon rates stay fixed when yields move.
No coupon date passes during a scenario; time and cash flows are held constant.

Negative yields are allowed when `1 + y/m > 0`. A zero coupon is allowed.
Negative coupon rates, nonpositive face/maturity, nonregular schedules, invalid
frequencies, and nonfinite inputs are rejected. Extremely ill-conditioned
inputs can exceed floating-point range; this is not arbitrary-precision software.

## Duration, DV01, convexity

```text
D_mac = sum(t_k * PV_k) / P
D_mod = D_mac / (1 + y/m) = -P'(y)/P
DV01_analytical = -P'(y)*0.0001 = P*D_mod*0.0001
C = P''(y)/P
  = sum([k*(k+1)/m^2] * PV_k / (1+y/m)^2) / P
dollar_convexity = P*C = P''(y)
```

Duration has year units; convexity has year-squared units under annualized
yield conventions. DV01 is USD per bp. For one long conventional bond it is
positive, meaning positive yield moves produce first-order losses.
Position DV01 is signed: a short has negative DV01.

An independent numerical estimate uses a central difference. With bump size
`b` measured in bp and `h = b*0.0001`:

```text
DV01_central = [P(y-h) - P(y+h)] / (2*b)
DV01_up      = [P(y)   - P(y+h)] / b
```

At `b=1`, the latter is the exact model loss for a one-bp upward move. It differs
slightly from derivative DV01 because it contains curvature. Dividing by `b`
keeps units in dollars **per bp** for custom bump sizes. Both bumped yields
must be in the valid pricing domain. Central difference has second-order
truncation error; one-sided difference has first-order error. Very tiny bumps
can suffer floating-point cancellation.

Modified duration is a proportional sensitivity to a **unit decimal** yield
change. To estimate a +1 percentage point move, multiply it by `0.01`, then
apply the minus sign. A duration of 5 implies about a 5% price loss for +100 bp,
not a 500% loss. Do not confuse a percentage-point yield move with a relative
percent change in yield.

## Scenario P&L

For `s` bp, `dy = s/10000`:

```text
Full repricing = q * [P(y+dy) - P(y)]
Duration only  = -q * DV01_analytical * s
Duration + convexity = -q*P*D_mod*dy + 0.5*q*P*C*dy^2
Error = approximation - full repricing
```

Convexity improves the local approximation for these plain bonds and moderate
shocks, but a second-order Taylor expansion is not globally exact and its
accuracy is not guaranteed under arbitrary stress. Repricing is inexpensive
here; precomputed sensitivities also explain exposures and support hedge sizing.

Nonparallel scenarios specify `(maturity, shock_bp)` nodes. We interpolate the
**shock** linearly at each bond's remaining maturity, with flat endpoints, and
change that bond's entire YTM by that shock. We do not discount different cash
flows at different node yields. This is a maturity-dependent YTM model, not a
spot/forward/par curve engine. Maturity-group DV01 assigns a bond's entire
DV01 to its maturity, so it must not be presented as key-rate duration.

The supplied Fed examples are invented:

| Scenario | 2Y | 5Y | 10Y | 30Y |
|---|---:|---:|---:|---:|
| Easing / steepening | -50 bp | -35 bp | -15 bp | +5 bp |
| Tightening / flattening | +50 bp | +35 bp | +15 bp | +5 bp |
| Opposing-end twist | +50 bp | +25 bp | -25 bp | -50 bp |

The labels describe possible shapes. They do not estimate how an actual Fed
decision will transmit to market yields or assign any event probabilities.

## Portfolio aggregation

Market value, dollar duration, dollar convexity, and DV01 add with position
signs. Gross market value is `sum(abs(q_i*P_i))`. For a common additive yield
shift across all bond YTMs:

```text
V = sum(q_i*P_i)
DV01_book = sum(q_i*DV01_i)
D_mod_book = sum(q_i*P_i*D_mod_i)/V
C_book = sum(q_i*P_i*C_i)/V
```

Normalized metrics return `None` if gross value is zero or
`abs(V) <= 1e-10*gross_market_value`. A small signed net denominator can make
ratios unintuitive; the dollar risk numbers are the preferred measures for
long/short books. A signed-net-normalized duration is not necessarily between
the individual bond durations. With different frequencies, a weighted Macaulay
duration is descriptive; there is no common `m` conversion for the whole book.

For nonparallel scenarios, sum each position's P&L using its own `dy_i`.
Applying one shock to aggregate DV01 would lose curve-shape information.

## Hedge sizing and remaining risk

For a positive-DV01 long unit of hedge bond `H`:

```text
q_H = (target_DV01 - DV01_book) / DV01_H
residual_DV01 = DV01_book + executed_q_H*DV01_H
```

Positive quantity buys; negative quantity sells/shorts. The default target is
zero. The hedge uses analytical DV01 consistently. A central-bump measure of
the resulting book may differ slightly from zero due to finite-bump curvature.
Optional lots round to the nearest multiple, with half lots away from zero;
the reported residual is the **actual resulting total DV01**, not total minus
target. Rounding alone leaves at most half a lot's DV01 of deviation from target.

The example hedge is a hypothetical cash bond. Its short sale changes net
market value; this project does not add a cash proceeds, financing, or collateral
leg. Raw scenario dollar P&L is compared before and after; this is not a
capital-normalized performance comparison.

A neutral parallel first derivative does not remove second derivatives,
twists, changes in spread, liquidity risk, or funding risk. Hedge sensitivity
also changes after a move, so neutrality requires remeasurement and possibly
rebalancing. No contract count or futures conversion factor is inferred from
the cash-bond unit count.

## Extensions worth implementing next

1. Calendar dates, day-count conventions, accrued interest, and irregular coupons.
2. Discount-factor curve bootstrapping and cash-flow-level key-rate bumps.
3. Separate spread risk, multiple risk factors, and multi-instrument hedge solves.
4. Futures-specific CTD/conversion-factor/basis calculations and funding legs.
5. Historical data with clear provenance, calibrated scenarios, and out-of-sample
   evaluation before making any predictive claims.

## Reference reading

These sources support the general concepts. The formulas above specify this
repository's conventions; no live quotes or numerical inputs were taken from them.

- [CME Group: Calculating the Dollar Value of a Basis Point](https://www.cmegroup.com/trading/interest-rates/calculating-the-dollar-value-of-a-basis-point.html)
  explains matching DV01 when sizing a hedge.
- [CME Group: DV01 calculation note (PDF)](https://www.cmegroup.com/trading/interest-rates/files/Calculating_the_Dollar_Value_of_a_Basis_Point.pdf)
  discusses numerical yield bumps.
- [FINRA: Duration and interest-rate risk](https://syndication.finra.org/content/duration-what-interest-rate-hike-could-do-your-bond-portfolio)
  explains price sensitivity and the distinction between duration measures.
