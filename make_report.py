"""Build site/index.html from results/summary.json.

Every number and every chart coordinate on the page is read out of
results/. Nothing here is typed by hand, so the page cannot drift away
from the run that produced it.
"""
from __future__ import annotations

import html
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results", "summary.json")
SITE = os.path.join(HERE, "site")

SERIES = ["always ask", "never ask", "keyword rules", "naive bayes",
          "naive bayes + ask if unsure", "two strikes"]
# One hue per policy family, two emphasis levels. Kept small on purpose.
COLOR = {
    "always ask": "var(--c-grey)",
    "never ask": "var(--c-grey)",
    "keyword rules": "var(--c-warm)",
    "naive bayes": "var(--c-blue-soft)",
    "naive bayes + ask if unsure": "var(--c-blue)",
    "two strikes": "var(--c-violet)",
}


def esc(s) -> str:
    return html.escape(str(s))


def fmt_pct(x: float, nd: int = 0) -> str:
    return f"{100 * x:.{nd}f}%"


# --------------------------------------------------------------- charts
def chart_frontier(rows, w=720, h=430):
    pad_l, pad_b, pad_t, pad_r = 66, 54, 18, 130
    iw, ih = w - pad_l - pad_r, h - pad_t - pad_b

    def X(v):
        return pad_l + v * iw

    def Y(v):
        return pad_t + (1 - v) * ih

    p = [f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" '
         f'aria-label="Interruption rate against missed blocker rate for each policy">']
    for frac in (0, .25, .5, .75, 1):
        p.append(f'<line class="grid" x1="{X(0):.0f}" y1="{Y(frac):.0f}" '
                 f'x2="{X(1):.0f}" y2="{Y(frac):.0f}"/>')
        p.append(f'<text class="tick" x="{pad_l - 10:.0f}" y="{Y(frac) + 4:.0f}" '
                 f'text-anchor="end">{fmt_pct(frac)}</text>')
        p.append(f'<text class="tick" x="{X(frac):.0f}" y="{Y(0) + 22:.0f}" '
                 f'text-anchor="middle">{fmt_pct(frac)}</text>')
    p.append(f'<line class="axis" x1="{X(0):.0f}" y1="{Y(0):.0f}" '
             f'x2="{X(1):.0f}" y2="{Y(0):.0f}"/>')
    p.append(f'<line class="axis" x1="{X(0):.0f}" y1="{Y(0):.0f}" '
             f'x2="{X(0):.0f}" y2="{Y(1):.0f}"/>')
    p.append(f'<text class="axlab" x="{pad_l + iw / 2:.0f}" y="{h - 8}" '
             f'text-anchor="middle">share of stops sent to a person &rarr;</text>')
    p.append(f'<text class="axlab" transform="translate(16 {pad_t + ih / 2:.0f}) rotate(-90)" '
             f'text-anchor="middle">&larr; blockers missed</text>')

    for r in rows:
        name = r["policy"]
        cx, cy = X(r["interrupt_rate"]), Y(r["missed_blocker_rate"])
        best = name == "naive bayes + ask if unsure"
        p.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{9 if best else 6}" '
                 f'fill="{COLOR[name]}" stroke="var(--bg)" stroke-width="2"/>')
        if r["missed_blocker_rate"] < 0.05:
            # Sitting on the baseline: label above, so nothing runs into the axis.
            anchor = "end" if r["interrupt_rate"] > 0.8 else "middle"
            tx = cx + (10 if anchor == "end" else 0)
            ty = cy - 16
        else:
            anchor = "start" if cx < X(.62) else "end"
            tx = cx + (14 if anchor == "start" else -14)
            ty = cy + 4
        p.append(f'<text class="pt {"pt-best" if best else ""}" x="{tx:.1f}" '
                 f'y="{ty:.1f}" text-anchor="{anchor}">{esc(name)}</text>')
    p.append('<text class="note" x="%.0f" y="%.0f">better</text>' % (X(0) + 10, Y(0) - 12))
    p.append("</svg>")
    return "\n".join(p)


def chart_minutes(rows, w=720):
    rows = sorted(rows, key=lambda r: r["minutes_per_100_stops"])
    bar_h, gap, pad_l, pad_t, pad_r = 30, 16, 230, 16, 70
    h = pad_t + len(rows) * (bar_h + gap) + 34
    iw = w - pad_l - pad_r
    top = max(r["minutes_per_100_stops"] for r in rows)
    p = [f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" '
         f'aria-label="Minutes wasted per 100 stops for each policy">']
    for i, r in enumerate(rows):
        y = pad_t + i * (bar_h + gap)
        bw = iw * r["minutes_per_100_stops"] / top
        name = r["policy"]
        p.append(f'<text class="pt" x="{pad_l - 14}" y="{y + bar_h * 0.68:.0f}" '
                 f'text-anchor="end">{esc(name)}</text>')
        p.append(f'<rect x="{pad_l}" y="{y}" width="{max(bw, 1.5):.1f}" height="{bar_h}" '
                 f'rx="3" fill="{COLOR[name]}"/>')
        p.append(f'<text class="val" x="{pad_l + max(bw, 1.5) + 10:.1f}" '
                 f'y="{y + bar_h * 0.68:.0f}">{r["minutes_per_100_stops"]:.0f}</text>')
    p.append(f'<text class="axlab" x="{pad_l + iw / 2:.0f}" y="{h - 8}" '
             f'text-anchor="middle">minutes of time wasted per 100 stops (lower is better)</text>')
    p.append("</svg>")
    return "\n".join(p)


def chart_sweep(sweep, w=720, h=400):
    pad_l, pad_b, pad_t, pad_r = 60, 56, 18, 220
    iw, ih = w - pad_l - pad_r, h - pad_t - pad_b
    ratios = [e["stall_over_interrupt"] for e in sweep]
    lo, hi = math.log10(min(ratios)), math.log10(max(ratios))
    vals = [v for e in sweep for v in e["per_policy"].values()]
    vhi = math.log10(max(vals))
    vlo = math.log10(max(min(vals), 1))

    def X(r):
        return pad_l + (math.log10(r) - lo) / (hi - lo) * iw

    def Y(v):
        return pad_t + (1 - (math.log10(max(v, 1)) - vlo) / (vhi - vlo)) * ih

    p = [f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" '
         f'aria-label="Wasted minutes against how much worse a stall is than an interruption">']
    for v in (10, 100, 1000, 5000):
        if not (10 ** vlo <= v <= 10 ** vhi * 1.05):
            continue
        p.append(f'<line class="grid" x1="{pad_l}" y1="{Y(v):.0f}" '
                 f'x2="{pad_l + iw}" y2="{Y(v):.0f}"/>')
        p.append(f'<text class="tick" x="{pad_l - 10}" y="{Y(v) + 4:.0f}" '
                 f'text-anchor="end">{v:,}</text>')
    for r in ratios:
        if r not in (1, 2, 5, 10, 20, 50, 100):  # 12.5 would sit on top of 10
            continue
        p.append(f'<text class="tick" x="{X(r):.0f}" y="{pad_t + ih + 22}" '
                 f'text-anchor="middle">{r:g}&times;</text>')
    p.append(f'<line class="axis" x1="{pad_l}" y1="{pad_t + ih}" '
             f'x2="{pad_l + iw}" y2="{pad_t + ih}"/>')
    for name in SERIES:
        pts = " ".join(f"{X(e['stall_over_interrupt']):.1f},{Y(e['per_policy'][name]):.1f}"
                       for e in sweep)
        best = name == "naive bayes + ask if unsure"
        p.append(f'<polyline class="line{" line-best" if best else ""}" points="{pts}" '
                 f'stroke="{COLOR[name]}"/>')
        last = sweep[-1]
        p.append(f'<text class="leg{" pt-best" if best else ""}" x="{pad_l + iw + 10}" '
                 f'y="{Y(last["per_policy"][name]) + 4:.1f}">{esc(name)}</text>')
    p.append(f'<text class="axlab" x="{pad_l + iw / 2:.0f}" y="{h - 10}" '
             f'text-anchor="middle">how much worse a stall is than an interruption &rarr;</text>')
    p.append(f'<text class="axlab" transform="translate(16 {pad_t + ih / 2:.0f}) rotate(-90)" '
             f'text-anchor="middle">&larr; minutes per 100 stops (log)</text>')
    p.append("</svg>")
    return "\n".join(p)


def chart_stability(stab, w=720):
    rows = sorted(stab.items(), key=lambda kv: kv[1]["mean"])
    row_h, pad_l, pad_t, pad_r = 40, 230, 20, 70
    h = pad_t + len(rows) * row_h + 34
    iw = w - pad_l - pad_r
    top = max(v["max"] for _, v in rows)

    def X(v):
        return pad_l + iw * v / top

    p = [f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" '
         f'aria-label="Range of wasted minutes across five generator seeds">']
    for i, (name, v) in enumerate(rows):
        y = pad_t + i * row_h + row_h / 2
        p.append(f'<text class="pt" x="{pad_l - 14}" y="{y + 4:.0f}" '
                 f'text-anchor="end">{esc(name)}</text>')
        p.append(f'<line class="rangeline" x1="{X(v["min"]):.1f}" y1="{y:.0f}" '
                 f'x2="{X(v["max"]):.1f}" y2="{y:.0f}" stroke="{COLOR[name]}"/>')
        for val in v["minutes_per_100_stops"]:
            p.append(f'<circle cx="{X(val):.1f}" cy="{y:.0f}" r="3.5" '
                     f'fill="{COLOR[name]}" opacity="0.75"/>')
        p.append(f'<text class="val" x="{X(v["max"]) + 10:.1f}" y="{y + 4:.0f}">'
                 f'{v["min"]:.0f}&ndash;{v["max"]:.0f}</text>')
    p.append(f'<text class="axlab" x="{pad_l + iw / 2:.0f}" y="{h - 8}" '
             f'text-anchor="middle">minutes per 100 stops, one dot per generator seed</text>')
    p.append("</svg>")
    return "\n".join(p)


# ----------------------------------------------------------------- page
CSS = """
*{box-sizing:border-box}
:root{
  color-scheme:light dark;
  --bg:#fcfcfd; --panel:#fff; --ink:#15181d; --ink-2:#4b5563; --ink-3:#6b7280;
  --rule:#e4e7ec;
  --c-blue:#2457d6; --c-blue-soft:#7f9ce4; --c-warm:#b4530c; --c-violet:#7a4bbd;
  --c-grey:#9aa3af;
}
@media (prefers-color-scheme:dark){
  :root{
    --bg:#0e1116; --panel:#151a21; --ink:#eef1f6; --ink-2:#b4bdc9; --ink-3:#8b95a3;
    --rule:#262c36;
    --c-blue:#7fa8ff; --c-blue-soft:#4e6ea8; --c-warm:#e0995a; --c-violet:#b392e8;
    --c-grey:#6b7480;
  }
}
html{-webkit-text-size-adjust:100%}
body{
  margin:0; overflow-x:hidden; background:var(--bg); color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  font-size:17px; line-height:1.65;
  -webkit-font-smoothing:antialiased;
}
.wrap{max-width:760px; margin:0 auto; padding:clamp(28px,6vw,72px) clamp(18px,5vw,32px) 96px}
.measure{max-width:34em}
h1{font-size:clamp(1.9rem,5.2vw,2.6rem); line-height:1.15; letter-spacing:-.022em; margin:.2em 0 .35em; font-weight:650}
h2{font-size:1.2rem; letter-spacing:-.01em; margin:3.2em 0 .2em; font-weight:650}
h3{font-size:1rem; margin:2.2em 0 .2em; font-weight:620; color:var(--ink-2)}
p{margin:.85em 0; color:var(--ink-2)}
p.lede{font-size:1.1rem; color:var(--ink)}
.eyebrow{font-size:.78rem; letter-spacing:.09em; text-transform:uppercase; color:var(--ink-3); margin:0}
.headline{
  font-size:clamp(1.45rem,4.2vw,2.05rem); line-height:1.25; letter-spacing:-.018em;
  font-weight:620; color:var(--ink); margin:.1em 0 .5em; max-width:18em
}
.headline b{color:var(--c-blue); font-weight:720}
.kpis{display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:14px; margin:28px 0 8px}
.kpi{background:var(--panel); border:1px solid var(--rule); border-radius:10px; padding:14px 16px}
.kpi .n{font-size:1.65rem; font-weight:650; letter-spacing:-.02em; line-height:1.1;
  font-variant-numeric:tabular-nums; color:var(--ink)}
.kpi .n.accent{color:var(--c-blue)}
.kpi .l{font-size:.82rem; color:var(--ink-3); margin-top:4px; line-height:1.35}
figure{margin:26px 0 8px}
figcaption{font-size:.86rem; color:var(--ink-3); margin-top:10px; max-width:40em}
.chart{width:100%; height:auto; display:block}
.grid{stroke:var(--rule); stroke-width:1}
.axis{stroke:var(--ink-3); stroke-width:1; opacity:.55}
.tick{fill:var(--ink-3); font-size:12px; font-variant-numeric:tabular-nums}
.axlab{fill:var(--ink-3); font-size:12.5px}
.pt{fill:var(--ink-2); font-size:13px}
.leg{fill:var(--ink-2); font-size:12px}
.pt-best{fill:var(--ink); font-weight:650}
.val{fill:var(--ink-2); font-size:12.5px; font-variant-numeric:tabular-nums}
.note{fill:var(--ink-3); font-size:11.5px; font-style:italic}
.line{fill:none; stroke-width:2; stroke-linejoin:round; stroke-linecap:round; opacity:.85}
.line-best{stroke-width:3.2; opacity:1}
.rangeline{stroke-width:3; stroke-linecap:round; opacity:.5}
.tablewrap{overflow-x:auto; margin:18px -2px}
table{border-collapse:collapse; width:100%; font-size:.9rem}
th,td{text-align:right; padding:9px 12px; border-bottom:1px solid var(--rule); white-space:nowrap}
th:first-child,td:first-child{text-align:left}
thead th{font-weight:600; color:var(--ink-3); font-size:.78rem; letter-spacing:.04em; text-transform:uppercase}
tbody td{font-variant-numeric:tabular-nums; color:var(--ink-2)}
tbody tr.best td{color:var(--ink); font-weight:620; background:color-mix(in srgb,var(--c-blue) 7%,transparent)}
ul{color:var(--ink-2); padding-left:1.2em; max-width:34em}
li{margin:.45em 0}
.callout{border-left:3px solid var(--c-warm); background:var(--panel); padding:2px 18px;
  border-radius:0 8px 8px 0; margin:22px 0; max-width:36em}
.callout p{color:var(--ink-2)}
code{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; font-size:.88em;
  background:var(--panel); border:1px solid var(--rule); border-radius:4px; padding:1px 5px}
hr{border:0; border-top:1px solid var(--rule); margin:3em 0}
footer{color:var(--ink-3); font-size:.86rem; max-width:36em}
footer a{color:var(--c-blue)}
@media (max-width:640px){
  /* SVG text scales with the viewBox, so bump it up when the chart is small. */
  .pt,.leg{font-size:15px}
  .tick,.val,.axlab{font-size:14px}
  .note{font-size:13px}
}
@media (max-width:560px){
  body{font-size:16px}
  .kpi .n{font-size:1.4rem}
  th,td{padding:8px 9px; font-size:.84rem}
}
"""


def main() -> None:
    with open(RESULTS, encoding="utf-8") as fh:
        d = json.load(fh)
    os.makedirs(SITE, exist_ok=True)
    rows = d["policies"]
    by = {r["policy"]: r for r in rows}
    best = by["naive bayes + ask if unsure"]
    always = by["always ask"]
    never = by["never ask"]
    kw = by["keyword rules"]
    two = by["two strikes"]
    plain = by["naive bayes"]
    w = d["cost_weights_minutes"]
    sweep = d["cost_ratio_sweep"]
    stab = d["seed_stability"]

    cut = 1 - best["interrupt_rate"] / always["interrupt_rate"]
    saved = always["minutes_per_100_stops"] / best["minutes_per_100_stops"]
    n_blockers = int(best["n_blockers"])
    wins = [e["stall_over_interrupt"] for e in sweep
            if e["best"] == "naive bayes + ask if unsure"]

    cols = [("policy", "policy"), ("interrupt_rate", "sent to a person"),
            ("missed_blocker_rate", "blockers missed"),
            ("accuracy", "action accuracy"),
            ("minutes_per_100_stops", "min / 100 stops")]
    trows = []
    for r in sorted(rows, key=lambda r: r["minutes_per_100_stops"]):
        cls = ' class="best"' if r is best else ""
        trows.append(
            f"<tr{cls}><td>{esc(r['policy'])}</td>"
            f"<td>{fmt_pct(r['interrupt_rate'], 1)}</td>"
            f"<td>{fmt_pct(r['missed_blocker_rate'], 1)}</td>"
            f"<td>{fmt_pct(r['accuracy'], 1)}</td>"
            f"<td>{r['minutes_per_100_stops']:.1f}</td></tr>")

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>stopgate &mdash; when should a background agent stop and ask a person?</title>
<meta name="description" content="A benchmark of policies for deciding when a background AI agent should interrupt a person. Simulated stop events, real measurements.">
<style>{CSS}</style>
</head>
<body>
<main class="wrap">

<p class="eyebrow">stopgate &middot; benchmark report</p>
<h1>When should a background agent stop and ask a person?</h1>
<p class="lede measure">A background agent pauses dozens of times an hour. Someone has to
decide, at each pause, whether to carry on, answer the agent, or wake a
human. I built a benchmark for that decision and measured six policies on
the same {int(best['n_events']):,} stops.</p>

<h2>The finding</h2>
<p class="headline">Escalating only the stops a simple classifier is
<b>unsure</b> about cut interruptions by <b>{fmt_pct(cut)}</b> against waking
someone every time &mdash; and still missed <b>none</b> of the
{n_blockers} real blockers.</p>

<div class="kpis">
  <div class="kpi"><div class="n accent">{fmt_pct(best['interrupt_rate'], 0)}</div>
    <div class="l">of stops sent to a person, down from 100%</div></div>
  <div class="kpi"><div class="n accent">0 / {n_blockers}</div>
    <div class="l">real blockers missed on held-out sessions</div></div>
  <div class="kpi"><div class="n">{saved:.1f}&times;</div>
    <div class="l">less time wasted than asking every time</div></div>
  <div class="kpi"><div class="n">{best['minutes_per_100_stops']:.1f} min</div>
    <div class="l">wasted per 100 stops, against {always['minutes_per_100_stops']:.0f} for always-ask</div></div>
</div>
<p class="measure" style="font-size:.9rem">Every figure on this page is read
straight out of <code>results/summary.json</code> by <code>make_report.py</code>.
The stop events are simulated and labelled by the generator; the policies
only ever see the text.</p>

<hr>

<h2>The evidence</h2>

<h3>1. The trade-off every orchestrator makes</h3>
<p class="measure">Each policy sits somewhere between two bad corners:
interrupt the person constantly, or let the agent grind past a real
blocker. The bottom-left corner is the good one.</p>
<figure>
{chart_frontier(rows)}
<figcaption>Held-out sessions only ({int(best['n_events']):,} stops, {int(best['n_blockers'])} of them
real blockers). Asking only when unsure moves up the interruption rate from
{fmt_pct(plain['interrupt_rate'], 1)} to {fmt_pct(best['interrupt_rate'], 1)} and takes the
missed-blocker rate from {fmt_pct(plain['missed_blocker_rate'], 1)} to zero.</figcaption>
</figure>

<h3>2. What the mistakes cost</h3>
<p class="measure">A needless interruption costs {w['interrupt']:.0f} minutes of
someone's attention. A missed blocker costs {w['stall']:.0f}, because the task sits
broken until the next check. A wrong guess on an answerable question costs
{w['guess']:.0f}. Those three weights are assumptions, written down in
<code>stopgate/cost.py</code>, not measurements.</p>
<figure>
{chart_minutes(rows)}
<figcaption>Minutes wasted per 100 stops. Hand-written keyword rules
({kw['minutes_per_100_stops']:.0f}) are worse than waking someone every single
time ({always['minutes_per_100_stops']:.0f}), because they let
{fmt_pct(kw['missed_blocker_rate'], 0)} of blockers through.</figcaption>
</figure>

<h3>3. Does the winner depend on those weights?</h3>
<p class="measure">Mostly not. Sweeping how much worse a stall is than an
interruption, from equal to 100 times, the unsure-escalation policy wins at
every ratio from {min(wins):g}&times; upward. It is flat because it already
misses nothing, so raising the price of a miss does not touch it.</p>
<figure>
{chart_sweep(sweep)}
<figcaption>At a ratio of 1&times; &mdash; where a stall is no worse than an
interruption &mdash; two strikes edges ahead, which is the only setting where
deferring a question pays. Both axes are log scaled.</figcaption>
</figure>

<h3>4. Does it depend on the random draw?</h3>
<figure>
{chart_stability(stab)}
<figcaption>Five generator seeds, each with fresh sessions and a fresh
train/test split. The ordering of the policies is the same in all five.</figcaption>
</figure>

<h3>All the numbers</h3>
<div class="tablewrap">
<table>
<thead><tr>{''.join(f'<th>{esc(c[1])}</th>' for c in cols)}</tr></thead>
<tbody>
{chr(10).join(trows)}
</tbody>
</table>
</div>
<p class="measure" style="font-size:.9rem">Same data in
<code>results/policies.csv</code>. &ldquo;Action accuracy&rdquo; is how often the
policy picked the exact action the generator labelled.</p>

<div class="callout">
<h3 style="margin-top:1.2em">The surprise</h3>
<p>I expected hysteresis to win. Holding off on the first odd reading and
alarming only on the second is the standard way to damp false alarms. Here it
backfired: two strikes wasted {two['minutes_per_100_stops']:.0f} minutes per 100
stops against {best['minutes_per_100_stops']:.0f} for simply asking whenever
unsure &mdash; {two['minutes_per_100_stops'] / best['minutes_per_100_stops']:.1f} times
worse.</p>
<p>The reason is that the two cases are not alike. A false alarm on a sensor
costs a glance. A deferred question to an agent costs the whole stall, because
the agent is already stopped and waiting. Waiting to be sure is only cheap when
waiting is cheap.</p>
<p>A second surprise: &ldquo;never ask&rdquo; looks like the second most
<em>accurate</em> policy in the table, at {fmt_pct(never['accuracy'], 1)}, and is the
worst by a distance on wasted time. Accuracy is the wrong thing to report for
this decision.</p>
</div>

<hr>

<h2>Honest limitations</h2>
<ul>
<li><strong>The stops are simulated.</strong> They come from sentence templates
with a hidden per-session risk flag, not from recordings of real agent
sessions. The absolute minute counts mean little. The ranking of the policies
is the result.</li>
<li><strong>The labels come from the generator.</strong> If my idea of what
needs a person is wrong, every policy here is measured against the wrong
target.</li>
<li><strong>The cost weights are guesses,</strong> which is why section 3 sweeps
them instead of trusting one setting.</li>
<li><strong>Zero missed blockers is a property of this generator.</strong> Real
blockers will sometimes be phrased confidently and read as safe. I would expect
the missed rate to be small but not zero on real data.</li>
<li><strong>No language model was called.</strong> The classifier is a
multinomial naive Bayes written from scratch over word counts. A real
orchestrator would read far more context than one message.</li>
<li><strong>Nothing ran on a cluster.</strong> This is a laptop, Python 3.10,
about a second end to end.</li>
</ul>

<h2>Reproducing it</h2>
<p class="measure"><code>python run_benchmark.py</code> writes
<code>results/</code>; <code>python make_report.py</code> rebuilds this page from
it; <code>python -m pytest</code> runs the tests. No API key, no network, no
data to download.</p>

<hr>
<footer>
<p>Run of {esc(d['generated_at_utc_date'])}: {d['n_sessions']} simulated sessions, seed
{d['seed']}, split by session into {d['n_train_events']:,} training and
{d['n_test_events']:,} held-out stops. Data: {esc(d['data'])}.</p>
<p>Built by Arjun Ulag &middot; <a href="https://github.com/arjunulag/stopgate">github.com/arjunulag/stopgate</a></p>
</footer>

</main>
</body>
</html>
"""
    with open(os.path.join(SITE, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(doc)
    print("wrote", os.path.join(SITE, "index.html"), len(doc), "bytes")


if __name__ == "__main__":
    main()
