"""The two charts: cash by week, and what changed from the base case. Amounts come in as millions."""
from textwrap import wrap

import numpy as np
import plotly.graph_objects as go

from planner import FLOOR, money

FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'
COLORS = {
    "light": {"surface": "#ffffff", "ink": "#191919", "soft": "#666666", "grid": "#e7e7e7", "axis": "#c2c2c2",
              "main": "#257de0", "band": "rgba(37,125,224,0.14)", "up": "#257de0", "down": "#ec4647", "total": "#8a8a8a"},
    "dark": {"surface": "#191919", "ink": "#efefef", "soft": "#9c9c9c", "grid": "#303030", "axis": "#474747",
             "main": "#338ced", "band": "rgba(51,140,237,0.20)", "up": "#338ced", "down": "#eb6263", "total": "#8a8a8a"}}
SETTINGS = {"displayModeBar": False, "scrollZoom": False, "doubleClick": False}


def style(fig, c, title, height, margin):
    fig.update_layout(title={"text": title, "font": {"size": 16, "color": c["ink"]}, "x": 0, "xref": "container", "y": 0.98, "yanchor": "top"},
                      height=height, margin=margin, dragmode=False, font={"family": FONT, "size": 13, "color": c["soft"]},
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      hoverlabel={"bgcolor": c["surface"], "bordercolor": c["axis"], "font": {"color": c["ink"], "family": FONT}})
    fig.update_xaxes(fixedrange=True, linecolor=c["axis"], gridcolor=c["grid"], zeroline=False)
    fig.update_yaxes(fixedrange=True, linecolor=c["axis"], gridcolor=c["grid"], zeroline=False)
    return fig


def cash_chart(weeks, base, mine, minimum, changed, mode="light"):
    c = COLORS[mode]
    x, name = list(weeks), "Your Case" if changed else "Forecast"
    b = lambda values: [v / 1000 for v in values]
    fig = go.Figure()
    fig.add_scatter(x=x, y=b(mine.high), mode="lines", line={"width": 0}, showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=x, y=b(mine.low), mode="lines", line={"width": 0}, fill="tonexty", fillcolor=c["band"], name="80% Range",
                    customdata=[(money(lo), money(hi)) for lo, hi in zip(mine.low, mine.high)],
                    hovertemplate="<b>%{customdata[0]} to %{customdata[1]}</b> 80% Range<extra></extra>")
    if changed:
        fig.add_scatter(x=x, y=b(base.closing), mode="lines", line={"width": 2, "color": c["total"]}, name="Base Case",
                        customdata=[money(v) for v in base.closing], hovertemplate="<b>%{customdata}</b> Base Case<extra></extra>")
    fig.add_scatter(x=x, y=b(mine.closing), mode="lines+markers", line={"width": 2, "color": c["main"]}, name=name,
                    marker={"size": 8, "color": c["main"], "line": {"width": 2, "color": c["surface"]}},
                    customdata=[money(v) for v in mine.closing], hovertemplate="<b>%{customdata}</b> " + name + "<extra></extra>")
    low = mine.lowest
    fig.add_annotation(x=x[low], y=mine.closing[low] / 1000, text=f"<b>{money(mine.closing[low])}</b>", showarrow=False,
                       yshift=20 if low < 3 else -24, xanchor="right" if low > 9 else "left" if low < 3 else "center", font={"color": c["ink"]})
    lines = [(minimum, "Minimum")] + ([(FLOOR, "Marker")] if minimum != FLOOR else [])
    for value, label in lines:
        fig.add_hline(y=value / 1000, line={"color": c["soft"], "width": 1.5, "dash": "6px,4px"}, layer="below")
        # Name the line at the end where cash is further away from it.
        gaps = np.minimum(abs(mine.closing - value), abs(base.closing - value))
        on_left = gaps[:4].min() > gaps[-4:].min()
        fig.add_annotation(xref="paper", x=0.005 if on_left else 1, y=value / 1000, text=f"{label}: {money(value)}", showarrow=False,
                           xanchor="left" if on_left else "right", yanchor="bottom", font={"color": c["soft"], "size": 12})
    style(fig, c, "Closing Cash Each Week", 440, {"l": 60, "r": 12, "t": 78, "b": 56})
    fig.update_layout(hovermode="x unified", legend={"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom", "traceorder": "reversed"})
    fig.update_xaxes(title={"text": "Week Of", "font": {"size": 13}}, tickangle=0, tickvals=x[::3], ticktext=[f"{w:%b} {w.day}" for w in x[::3]], showgrid=False,
                     unifiedhovertitle={"text": "Week of %{x|%B %-d}"}, showspikes=True, spikemode="across", spikethickness=1,
                     spikedash="solid", spikecolor=c["axis"])
    fig.update_yaxes(title={"text": "Billions of Dollars", "font": {"size": 13}}, tickformat=",.0f", rangemode="tozero")
    return fig


def bridge_chart(base_cash, mine_cash, parts, mode="light"):
    c = COLORS[mode]
    names = ["<br>".join(wrap(name, 20)) for name in ["Base Case"] + [name for name, _ in parts] + ["Your Case"]]
    short = lambda amount: money(amount).replace(" billion", "B").replace(" trillion", "T")
    starts, sizes, colors, labels, running = [0], [base_cash], [c["total"]], [short(base_cash)], base_cash
    for _, amount in parts:
        starts.append(running)
        sizes.append(amount)
        colors.append(c["up"] if amount > 0 else c["down"])
        labels.append(("+" if amount > 0 else "") + short(amount))
        running += amount
    starts, sizes, colors, labels = starts + [0], sizes + [mine_cash], colors + [c["total"]], labels + [short(mine_cash)]
    fig = go.Figure(go.Bar(y=names, x=[s / 1000 for s in sizes], base=[s / 1000 for s in starts], orientation="h", width=0.55,
                           marker={"color": colors, "cornerradius": 3}, customdata=labels, hovertemplate="%{y}<br><b>%{customdata}</b><extra></extra>"))
    # Labels sit to the right of each bar, whichever way the bar runs.
    for name, start, size, label in zip(names, starts, sizes, labels):
        fig.add_annotation(x=max(start, start + size, 0) / 1000, y=name, text=label, showarrow=False, xanchor="left", xshift=6, font={"color": c["ink"]})
    ends = [0] + starts + [s + z for s, z in zip(starts, sizes)]
    span = (max(ends) - min(ends)) / 1000 or 1
    style(fig, c, "What Changed Closing Cash", 110 + 42 * len(names), {"l": 10, "r": 8, "t": 44, "b": 56})
    fig.update_xaxes(title={"text": "Billions of Dollars", "font": {"size": 13}}, tickformat=",.0f", range=[min(ends) / 1000 - 0.02 * span, max(ends) / 1000 + 0.32 * span], nticks=5)
    fig.update_yaxes(autorange="reversed", showgrid=False, automargin=True)
    return fig
