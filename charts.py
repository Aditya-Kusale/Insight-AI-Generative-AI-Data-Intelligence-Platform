"""Chart defaults shared by Data Agent and Visual Analyzer."""

import plotly.express as px

PALETTE = ["#007957", "#3fbe95", "#314b62", "#a8c856", "#8288bd", "#eda963"]


def build_chart(frame, kind, x, y=None, *, compact=False, dollars=False):
    if kind == "Pie":
        if frame[y].dropna().lt(0).any() or frame[y].sum() <= 0:
            raise ValueError("Choose a positive measure for a pie chart.")
        fig = px.pie(frame, names=x, values=y, hole=0.53, color_discrete_sequence=PALETTE)
    elif kind == "Histogram":
        fig = px.histogram(frame, x=x)
    elif kind == "Line":
        fig = px.line(frame, x=x, y=y, markers=len(frame) <= 100)
        fig.update_traces(line_width=3, marker_size=8)
    elif kind == "Scatter":
        fig = px.scatter(frame, x=x, y=y)
    else:
        fig = px.bar(frame, x=x, y=y)
        if compact:
            fig.update_traces(marker_color=["#00805e"] + ["#59c7a0"] * (len(frame) - 1))
    if kind == "Line":
        fig.update_traces(line_color=PALETTE[0], marker_color=PALETTE[0])
    elif kind != "Pie" and not compact:
        fig.update_traces(marker_color=PALETTE[0])
    fig.update_layout(
        height=292 if compact else 390,
        margin={"l": 5, "r": 8, "t": 12, "b": 4},
        template="plotly_white",
        bargap=0.33,
        barcornerradius=6,
        colorway=PALETTE,
        font={"family": "Arial, sans-serif", "size": 12, "color": "#5e726a"},
        hoverlabel={"bgcolor": "#153c34", "font_color": "#ffffff"},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_yaxes(
        gridcolor="#e3ebe7",
        griddash="dot",
        zerolinecolor="#e3ebe7",
        tickprefix="$" if dollars else "",
        automargin=True,
    )
    fig.update_xaxes(showgrid=False, ticklabelstandoff=7, automargin=True)
    if compact:
        fig.update_xaxes(title=None, type="category")
        fig.update_yaxes(title=None)
    return fig
