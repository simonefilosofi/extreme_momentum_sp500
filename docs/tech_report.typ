// ---------- Style ----------
#let accent = rgb("176b85")
#let ink = rgb("202b34")
#let muted = rgb("52616c")
#let tint = rgb("eef4f6")
#let short-title = [Extreme momentum in the S&P 500]

#set document(
  title: "Extreme momentum in the S&P 500",
  author: ("Edoardo Cocciò", "Mattia Sebastiani", "Simone Filosofi", "Matteo Perrucci"),
)
#set page(
  paper: "a4",
  margin: (x: 2cm, top: 2.3cm, bottom: 2.1cm),
  header: context if here().page() > 1 {
    set text(size: 8.5pt, fill: muted)
    short-title
    h(1fr)
    [Data-Driven Models for Investment]
    v(-0.55em)
    line(length: 100%, stroke: 0.4pt + muted.lighten(50%))
  },
  footer: context {
    set text(size: 8.5pt, fill: muted)
    h(1fr)
    counter(page).display("1 of 1", both: true)
    h(1fr)
  },
)
#set text(font: "Libertinus Serif", size: 10.5pt, fill: ink, lang: "en")
#set par(justify: true, leading: 0.5em, spacing: 0.75em)

#show heading.where(level: 1): it => block(above: 1.3em, below: 0.6em, sticky: true)[
  #set text(size: 12.5pt, weight: "bold", fill: accent)
  #it.body
]

#set math.equation(numbering: none)
#show math.equation.where(block: true): set block(above: 0.55em, below: 0.55em)

// Tables: booktabs rules, no vertical lines.
#set table(stroke: none, inset: (x: 6pt, y: 3.2pt))
#show table.cell.where(y: 0): set text(weight: "bold")
#let rule-thick = table.hline(stroke: 0.9pt + ink)
#let rule-thin = table.hline(stroke: 0.45pt + ink)

// Captions: bold label in accent, small text; tables captioned above.
#show figure.caption: it => {
  set text(size: 9pt)
  set par(justify: false)
  text(weight: "bold", fill: accent)[#it.supplement #context it.counter.display(it.numbering).]
  [ ]
  it.body
}
#show figure.where(kind: table): set figure.caption(position: top)
#show figure: set block(breakable: false, above: 1.1em, below: 1.1em)
#set figure(gap: 0.6em)

#let note(body) = block(above: 0.5em, width: 100%)[
  #set text(size: 8.5pt, fill: muted)
  #set align(left)
  #set par(justify: true)
  #body
]

// Side experiment box: tested, not part of the delivered system.
#let side(tag: true, body) = block(
  width: 100%,
  fill: tint,
  stroke: (left: 2pt + accent),
  inset: (x: 10pt, top: 4pt, bottom: 9pt),
  above: 1.3em,
  below: 1.3em,
  breakable: true,
)[
  #if tag { place(top + right, dy: 6pt, text(size: 7.5pt, weight: "bold", fill: accent, tracking: 0.06em)[TESTED, NOT SELECTED]) }
  #show heading.where(level: 1): set block(above: 0.7em)
  #body
]

// ---------- Title block ----------
#block(below: 1.4em)[
  #text(size: 21pt, weight: "bold", fill: accent)[Extreme momentum in the S&P 500]
  #v(0.25em)
  #text(size: 11pt)[Group mid-term project, Data-Driven Models for Investment]
  #v(0.15em)
  #text(size: 10pt, fill: muted)[Edoardo Cocciò, Mattia Sebastiani, Simone Filosofi, Matteo Perrucci]
  #v(0.2em)
  #line(length: 100%, stroke: 0.8pt + accent)
]

= Idea
Each January, buy the S&P 500 stocks with the most extreme positive past returns and hold them subject to exit rules. The open question is which version of this rule to trade, and whether past data can identify that version reliably.

= Data and timing
The backtest runs from 1972 to 2026-10-29 on point-in-time S&P 500 membership and daily prices adjusted for splits and dividends. Eligible stocks must be members and tradeable at the decision close, with at least 200 valid daily returns in the last 252 trading days. Removed and delisted stocks remain in the historical universe.

Every decision uses information at a close and trades at the next close. December's last close sets the January ranking. Trades cost 10 bp of traded notional; cash earns 0%, and there is no leverage. Sharpe ratios use the three-month T-bill rate, compounded daily. SPY total return is the benchmark from 1995; before then, an equal-weight index of point-in-time members supplies only the market-filter signal.

= One momentum rule
For stock $i$, let $P_(i,t)$ be its adjusted price at decision close $t$, and $L$ the lookback in months:
$ M_(i,t)(L) = P_(i,t) / P_(i,t-21L) - 1. $
Momentum $M$ is the stock's return over $21L$ trading days; for a shorter history, the first price inside the window replaces the starting price.

Let $S$ be the set of the $N$ highest-ranked eligible stocks and $e$ the next close:
$ q_(i,e) = 1/N quad (i in S). $
Each selected stock receives the same entry weight $q$; all others receive zero, and weights drift with prices while held.

For portfolio value $V_t$, January entry value $V_e$, and stop fraction $s$, the exit condition is
$ V_t <= (1-s) V_e. $
A breach sells the whole portfolio at the next close and keeps it in cash until January; this is an entry-value stop, not a trailing stop.

For market total-return index $B_t$, with $j$ counting trading days back, the optional filter permits investment when
$ B_t >= (1/200) sum_(j=0)^199 B_(t-j). $
At December's decision close and each month-end, the filter compares the index with its 200-day average; it exits below the average and re-enters the same picks at equal weights when at or above it, trading at the next close unless already stopped.

= The grid and the final system
The grid contains $7 times 4 times 7 times 2 = 392$ configurations: $N in {2,3,4,5,7,10,20}$; $L in {3,6,9,12}$ months; stops of none, 10%, 15%, 20%, 25%, 35% or 50%; and the market filter off or on.

The selected *full-grid ensemble* assigns equal capital to every configuration each January. Let $c$ index configurations, $N_c$ be their holding counts, and $h_(i,c,t)$ equal one when configuration $c$ holds stock $i$ at close $t$, zero otherwise:
$ w_(i,t)^"target" = 1/392 sum_(c=1)^392 h_(i,c,t)/N_c. $
The stock's target weight sums its allocations across all configurations that hold it; these are allocation weights, while actual portfolio weights drift between trades. Its signal is $+1$ when this sum is positive and $0$ otherwise. Each configuration applies its own exits, so aggregate exposure can fall gradually. There is no short position.

= How the method was chosen
The best configuration did not stay best: the correlation of configuration Sharpe between 1972-2000 and 2001-2018 was −0.23. Each January in the 1985-2018 walk-forward, configurations were scored on an expanding history beginning in 1972 and ending at the previous decision close.

The six original candidates chose the best configuration, an equal-capital ensemble of the top 5, 10 or 20, the configuration with the best mean score across its grid neighbourhood, or the whole grid. The fixed selection rule chose the method with the highest walk-forward Sharpe. The full grid won; later candidates did not displace it.

#figure(
  caption: [Walk-forward comparison of the candidate methods.],
  {
    table(
      columns: (1fr, auto, auto, auto, auto),
      align: (left, right, right, right, right),
      fill: (x, y) => if y == 6 { tint } else { none },
      rule-thick,
      table.header([Method, 1985-2018], [CAGR], [Vol.], [Sharpe], [Max. DD]),
      rule-thin,
      [Best single configuration], [11.3%], [20.9%], [0.46], [−64.9%],
      [Top 5 ensemble], [13.8%], [22.2%], [0.55], [−62.3%],
      [Top 10 ensemble], [13.7%], [22.8%], [0.54], [−65.0%],
      [Top 20 ensemble], [14.7%], [23.4%], [0.56], [−65.2%],
      [Neighbourhood best], [10.0%], [31.7%], [0.36], [−69.0%],
      [*Full-grid ensemble (selected)*], [*15.6%*], [*20.4%*], [*0.65*], [*−46.6%*],
      table.hline(stroke: 0.3pt + muted.lighten(40%)),
      [Full grid + Beige Book (later)], [15.2%], [20.6%], [0.63], [−52.7%],
      [Full grid + change filter (later)], [13.8%], [19.2%], [0.60], [−45.5%],
      [Full grid, vol-targeted (later)], [13.2%], [16.6%], [0.63], [−35.2%],
      rule-thick,
    )
    note[CAGR is compound annual growth; Vol. is annualised volatility; Max. DD is maximum drawdown. All results include trading costs. “Later” means added after the test period had been seen.]
  },
)

#side(tag: false)[
= Volatility targeting: tested, not selected
This candidate reduces the whole ensemble's exposure when recent volatility is high. It was added after the test period had been seen and judged on development data only. The 126-day window follows Barroso and Santa-Clara (2015). At month-end close $m$, let $r$ be the unscaled ensemble's daily returns:
$ sigma_m = sqrt(252) "sd"(r_(m-125), dots, r_m). $
Realised volatility $sigma_m$ annualises the sample standard deviation of the last 126 daily returns.

Let $K_m$ count month-ends with valid volatility observations through the current month, and $k$ index them:
$ tau_m = 1/K_m sum_(k=1)^(K_m) sigma_k. $
The target $tau_m$ is the running average of those month-end volatilities, using history from 1972.
$ a_m = min(1, tau_m/sigma_m). $
Exposure $a_m$ is capped at full investment, traded at the next close, with the balance in cash; exposure stays full until the window is available and each change costs 10 bp on the amount traded.

For a hypothetical target of 10% and realised volatility of 20%, exposure is 50% and the other 50% stays in cash. In development, the overlay cut volatility from 20.4% to 16.6% and drawdown from −46.6% to −35.2%, but Sharpe fell from 0.65 to 0.63 (one-sided bootstrap $p$-value 0.35). The Sharpe-based rule therefore rejected it.

#figure(
  image("figures/vol_target_exposure.png", width: 80%),
  caption: [Volatility-targeted exposure, 1985-2018. Average exposure was 87%; it reached a minimum of 36% in July 2000.],
)
]

#side[
= Decision-model experiments
Two later candidates used the Jev model to read Fed Beige Book summaries: one left the market on “contracting”, the other on “weaker” activity than the previous report. Both used a seven-day publication lag and month-end decisions, and both lost on development Sharpe. They were added after the test had been seen and are not part of the final system. A sector cap was discarded because the model's sector labels carried future information about which stocks survived in the index.
]

= Out-of-sample results: 2019 to 2026-10-29
The final ensemble earned more than SPY, with slightly higher Sharpe and a deeper drawdown. The saved test evaluated the system fixed in development; it did not include volatility targeting or the Beige Book filters.

#figure(
  caption: [Saved out-of-sample test of the final system against SPY.],
  table(
    columns: (1fr, auto, auto, auto, auto, auto),
    align: (left, right, right, right, right, right),
    fill: (x, y) => if y == 1 { tint } else { none },
    rule-thick,
    table.header([System], [CAGR], [Vol.], [Sharpe], [Max. DD], [\$100 to]),
    rule-thin,
    [*Full-grid ensemble*], [26.7%], [30.4%], [0.84], [−40.8%], [\$636],
    [SPY buy and hold], [17.2%], [19.2%], [0.78], [−33.7%], [\$345],
    rule-thick,
  ),
)

#figure(
  image("figures/equity_test.png", width: 80%),
  caption: [Saved test equity curves, starting at 100. The late surge and reversal dominate the ensemble's path.],
)

The Sharpe advantage is +0.06, with a one-sided paired block-bootstrap $p$-value of 0.39 (63-day blocks, 5,000 draws). It is not statistically significant. Most excess return came from 2026: the ensemble returned +99.6% through 2026-10-29, versus +13.7% for SPY. Over the full years 2019-2025, Sharpe was 0.76 versus 0.77. The test's −40.8% drawdown followed the sharp rally in concentrated memory and storage stocks in 2026.

= Weaknesses
#set list(indent: 0.4em, body-indent: 0.6em, spacing: 0.6em, marker: text(fill: accent)[•])
- A small, statistically insignificant Sharpe advantage and returns dominated by 2026 leave little evidence of a repeatable edge over SPY.
- Many configurations own the same winners. Equal capital across rules still leaves substantial stock concentration and exposure to sudden reversals.
- The month-end filter reacts slowly, and the portfolio stop executes only at the next close. Neither guarantees a limit on realised losses.
- Flat 10 bp costs understate trading costs in early decades. Later experiments followed inspection of the test, so they need a fresh holdout before any claim of out-of-sample success.
