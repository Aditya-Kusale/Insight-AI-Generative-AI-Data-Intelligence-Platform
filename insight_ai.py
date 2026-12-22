"""InsightAI Streamlit workspace. Run with streamlit run insight_ai.py."""

import base64
import csv
import sqlite3
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from charts import build_chart
from data import (
    EXAMPLES,
    export_csv,
    generate_insights,
    generate_sql,
    query,
    read_csv,
    schema,
)

st.set_page_config(page_title="InsightAI", page_icon=":material/insights:", layout="wide")
state = st.session_state
ASSETS = Path(__file__).with_name("assets")
AGENT, ANALYZER, WIZARD = "Data Agent", "Visual Analyzer", "BI Wizard"


def stylesheet():
    css = (ASSETS / "style.css").read_text()
    for name in ["wave", "logo"]:
        encoded = base64.b64encode((ASSETS / f"{name}.svg").read_bytes()).decode()
        css = css.replace(f"{name.upper()}_SVG", encoded)
    return css


def setting(name, fallback=""):
    try:
        return st.secrets.get(name, fallback)
    except StreamlitSecretNotFoundError:
        return fallback


def provider_name():
    # A custom endpoint can contain credentials, a query token or a private path.
    try:
        endpoint = urlsplit(setting("selected_base_url", "https://api.openai.com/v1"))
        return endpoint.hostname or "the configured provider"
    except ValueError:
        return "the configured provider"


def model():
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        api_key=api_key,
        model=state.model,
        temperature=state.temp,
        top_p=state.top_p,
        base_url=setting("selected_base_url", "https://api.openai.com/v1"),
        timeout=30,
        max_retries=1,
    )


def go(page):
    state.page = page


def set_source(source):
    state.source = source
    state.pop("analysis", None)
    state.pop("explore", None)


def run(title, sql):
    result = query(title, sql)
    if result.frame.empty:
        raise ValueError("This query returned no rows. Try a wider filter.")
    state.result = result
    set_source("agent")


def example(title):
    state.question, sql = EXAMPLES[title]
    run(title, sql)


def navbar():
    with st.container(key="navbar", horizontal=True, vertical_alignment="center"):
        st.html('<div class="logo">InsightAI</div>', width="content")
        with st.container(key="pages", horizontal=True, gap="xxsmall", width="content"):
            for page, icon in [(AGENT, "auto_awesome"), (ANALYZER, "bar_chart"), (WIZARD, "lightbulb")]:
                st.button(
                    page,
                    type="primary" if page == state.page else "tertiary",
                    icon=f":material/{icon}:",
                    on_click=go,
                    args=(page,),
                )
        with st.popover("AI settings", icon=":material/tune:", key="settings"):
            st.subheader("AI settings")
            token = st.text_input("OpenAI API key", type="password", key="token", placeholder="sk-…")
            api_key = token.strip() or setting("OPENAI_API_KEY") or setting("openai_api_key")
            if api_key:
                st.caption("API key configured. Clear your entry to use any server key.")
            else:
                st.caption(
                    "Add a key for custom questions and AI analysis. Example queries and charts work without one."
                )
            st.selectbox("Model", ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"], key="model")
            st.slider("Temperature", 0.0, 1.0, 0.1, 0.05, key="temp")
            st.slider("Top P", 0.1, 1.0, 0.9, 0.05, key="top_p")
            st.caption(f"Requests go to {provider_name()}.")
    return api_key


@st.dialog("Edit SQL", width="large")
def edit_sql():
    st.caption("Run one read-only SELECT statement against Chinook.db.")
    with st.form("editor", border=False):
        sql = st.text_area("SQL query", state.result.sql, height=195)
        if st.form_submit_button("Run SQL", type="primary", icon=":material/play_arrow:"):
            try:
                run("Custom query", sql)
                state.question = ""
                st.rerun()
            except (ValueError, TypeError, sqlite3.Error) as err:
                st.error(str(err))


@st.dialog("Import CSV")
def upload():
    file = st.file_uploader("Choose a UTF-8 CSV", type="csv", max_upload_size=10)
    st.caption("Use unique, nonblank column names. Maximum 100,000 rows and 150 columns.")
    preserve = st.checkbox(
        "Preserve codes and leading zeros",
        value=True,
        help="Keep codes like 00123 and NA. Only empty fields count as missing. "
        "Turn this off to use standard pandas number and missing-value detection.",
    )
    if st.button("Import data", type="primary", disabled=file is None):
        try:
            state.csv = read_csv(file, preserve_codes=preserve)
            state.filename = file.name
            set_source("csv")
            st.rerun()
        except (UnicodeError, csv.Error, pd.errors.ParserError, pd.errors.EmptyDataError):
            st.error(
                "Use comma-separated UTF-8 text with a header, consistent records and properly quoted values."
            )
        except ValueError as err:
            st.error(str(err))


def select_source():
    with st.container(horizontal=True, vertical_alignment="center", key="source"):
        st.html("<span class='label'>Data source</span>", width="content")
        options = {"agent": f"Chinook · {state.result.title}"}
        if "csv" in state:
            options["csv"] = f"CSV · {state.filename}"
        choice = st.selectbox(
            "Data source",
            list(options),
            index=list(options).index(state.source),
            format_func=options.get,
            label_visibility="collapsed",
            icon=":material/database:",
            width=310,
        )
        if choice != state.source:
            set_source(choice)
            st.rerun()
        if "csv" in state and st.button("Remove CSV", icon=":material/close:", type="tertiary"):
            del state.csv, state.filename
            set_source("agent")
            st.rerun()
    return state.csv if state.source == "csv" else state.result.frame


def header():
    with st.container(
        horizontal=True, vertical_alignment="center", horizontal_alignment="distribute", key="heroheader"
    ):
        title = {AGENT: "Ask your data", ANALYZER: "Visual Analyzer", WIZARD: "BI Wizard"}[state.page]
        st.html(f"<h1>{title}</h1>", width="content")
        if state.page == AGENT:
            with st.popover("Chinook.db", icon=":material/database:", key="schema"):
                st.subheader("Chinook.db")
                st.caption("Sample music store · Read-only SQLite")
                table = schema()
                selected = st.selectbox("Table", list(table), index=list(table).index("Invoice"))
                st.code(table[selected], language="sql", wrap_lines=True, height=260)
        elif st.button("Import CSV", icon=":material/upload:", key="upload"):
            upload()


def ask():
    with (
        st.form("ask", border=False),
        st.container(horizontal=True, vertical_alignment="center", key="prompt", gap="xxsmall"),
    ):
        question = st.text_input(
            "Ask about Chinook",
            key="question",
            placeholder="Ask a question about the music store…",
            icon=":material/auto_awesome:",
            label_visibility="collapsed",
            max_chars=1000,
        )
        submitted = st.form_submit_button(
            "Run query", type="primary", icon=":material/arrow_forward:", icon_position="right"
        )
    with st.container(key="examples", horizontal=True, vertical_alignment="center", gap="xsmall"):
        st.html("<span>Try</span>", width="content")
        for title in EXAMPLES:
            st.button(title, key=title, on_click=example, args=(title,))
    return question.strip(), submitted


def handle_question(question):
    for title, (text, sql) in EXAMPLES.items():
        if question.casefold() == text.casefold():
            run(title, sql)
            st.toast(
                f"Loaded {len(state.result.frame):,} rows from Chinook.", icon=":material/check_circle:"
            )
            return
    if not question:
        st.info("Enter a question or choose an example.")
    elif not api_key:
        st.info(
            "For a custom question, add an API key in AI settings. You can also try an example or edit the SQL below for free."
        )
    else:
        with st.spinner("Querying Chinook…"):
            try:
                sql = generate_sql(model(), question)
                run(question, sql)
            except (sqlite3.Error, TypeError, ValueError):
                st.warning("No usable result. Try rephrasing your question or editing the SQL.")
            except Exception:  # noqa: BLE001 - provider errors can include credentials
                st.error("Couldn’t reach the AI model. Check your API key, model access and connection.")


def download(frame, *, uploaded=False):
    # Give the two sources distinct actions while Streamlit refreshes the chart.
    st.download_button(
        "Export uploaded CSV" if uploaded else "Export CSV",
        export_csv(frame),
        "insightai-upload.csv" if uploaded else "insightai.csv",
        "text/csv",
        icon=":material/download:",
        on_click="ignore",
        help="Formula-like text is prefixed with an apostrophe for spreadsheets.",
    )


def heading(text):
    st.html(f"<h2>{escape(text)}</h2>", width="content")


def plot(figure):
    st.plotly_chart(
        figure, theme=None, width="stretch", config={"displayModeBar": False, "scrollZoom": False}
    )


def agent():
    with st.container(key="hero"):
        header()
        question, submitted = ask()
    if submitted:
        handle_question(question)
    result = state.result
    frame = result.frame
    with st.container(
        key="report", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"
    ):
        heading(result.title)
        with st.container(horizontal=True, width="content", gap="xsmall", key="actions"):
            if st.button("Edit SQL", icon=":material/code:"):
                edit_sql()
            download(frame)
    if result.truncated:
        st.caption(f"Only the first {len(frame):,} rows are loaded.")
    numeric = frame.select_dtypes(include="number").columns
    if len(numeric) and len(frame.columns) > 1:
        graph, table = st.columns([1.15, 1], gap="medium")
        with graph, st.container(key="chart", border=True):
            x, y = frame.columns[0], numeric[-1]
            if x == y:
                x = frame.columns[1]
            with st.container(
                horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"
            ):
                st.html(f"<h3>{escape(y)} by {escape(x)}</h3>", width="content")
                kind = st.segmented_control(
                    "Chart type",
                    ["Bar", "Line"],
                    default="Bar",
                    required=True,
                    label_visibility="collapsed",
                )
            st.caption(f"First {min(len(frame), 8)} of {len(frame):,} rows")
            plot(
                build_chart(
                    frame.head(8),
                    kind,
                    x,
                    y,
                    compact=True,
                    dollars=y == "Revenue" and result.title in EXAMPLES,
                )
            )
    else:
        table = st.container()
    with table, st.container(key="table", border=True):
        with st.container(
            horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"
        ):
            st.html("<h3>Query results</h3>", width="content")
            st.button(
                "Visualize",
                type="tertiary",
                icon=":material/arrow_forward:",
                icon_position="right",
                on_click=visualize,
            )
        st.caption(f"{len(frame):,} rows · {len(frame.columns)} columns")
        settings = (
            {"Revenue": st.column_config.NumberColumn(format="$%.2f")}
            if result.title in EXAMPLES
            else {}
        )
        st.dataframe(
            frame,
            hide_index=True,
            height=min(292, 36 * (len(frame) + 1) + 2),
            column_config=settings,
            row_height=36,
        )


def visualize():
    set_source("agent")
    go(ANALYZER)


def explore(frame):
    try:
        import pygwalker

        # The standalone explorer runs in the browser. The old StreamlitRenderer
        # requires a Tornado server, which modern Streamlit no longer uses.
        explorer = pygwalker.to_html(frame, appearance="light", height="820px")
        st.iframe(explorer, height=850, alt="PygWalker data explorer")
    except Exception:  # noqa: BLE001 - keep the chart builder usable on renderer failures
        st.warning("PygWalker couldn’t load. You can still use the chart builder above.")


def analyzer(frame):
    with st.container(key="builder", border=True):
        heading("Chart builder")
        numeric = frame.select_dtypes(include="number").columns.tolist()
        options = ["Bar", "Line", "Scatter", "Histogram", "Pie"] if numeric else ["Histogram"]
        a, b, c = st.columns(3)
        kind = a.selectbox("Chart type", options)
        x = b.selectbox("X-axis", frame.columns)
        y = None
        if kind != "Histogram":
            y = c.selectbox("Y-axis", numeric, index=len(numeric) - 1)
        if len(frame) > 5000:
            st.caption("Showing the first 5,000 rows in the chart.")
        try:
            is_currency = state.source == "agent" and state.result.title in EXAMPLES and y == "Revenue"
            plot(build_chart(frame.head(5000), kind, x, y, dollars=is_currency))
        except (TypeError, ValueError) as err:
            st.warning(f"Choose a different chart or measure. {err}")
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        heading("Source data")
        download(frame, uploaded=state.source == "csv")
    source_name = state.filename if state.source == "csv" else state.result.title
    st.html(f"<small>{escape(source_name)} · {len(frame):,} rows · {len(frame.columns)} columns</small>")
    st.dataframe(frame, hide_index=True)
    if st.toggle("Open PygWalker explorer", key="explore"):
        explore(frame)


def column_profile(frame, missing):
    """Show completeness without needing to scroll through wide statistical tables."""
    rows = []
    # Stable order keeps the original column order when counts are equal.
    for name, gaps in missing.sort_values(ascending=False, kind="stable").items():
        series = frame[name]
        if pd.api.types.is_bool_dtype(series):
            kind, symbol = "Boolean", "T/F"
        elif pd.api.types.is_numeric_dtype(series):
            kind, symbol = "Number", "#"
        else:
            kind, symbol = "Text", "Aa"
        filled = len(frame) - gaps
        percent = filled * 100 / len(frame)
        label = f"{percent:.1f}".removesuffix(".0") + "%"
        if gaps and label == "100%":
            label = ">99.9%"
        if filled and label == "0%":
            label = "<0.1%"
        rows.append(
            f'<div class="field-row {kind.lower()}">'
            f'<span class="field-symbol" aria-hidden="true">{symbol}</span>'
            f'<div class="field-name"><strong>{escape(str(name))}</strong><small>{kind}</small></div>'
            f'<span class="distinct">{series.nunique():,} unique</span>'
            f'<span class="missing{" has-gaps" if gaps else ""}">{gaps:,} missing</span>'
            f'<div class="coverage"><span class="coverage-track" aria-hidden="true">'
            f'<span style="width:{percent:.5f}%"></span></span>{label} filled</div></div>'
        )
    st.html('<div class="field-list" role="region" aria-label="Column completeness">'
            + "".join(rows) + "</div>")


def wizard(frame):
    with st.container(key="summary", border=True):
        heading("Dataset overview")
        rows, columns, gaps = st.columns([1, 1, 1.5], wrap=False)
        rows.metric("Rows", f"{len(frame):,}")
        columns.metric("Columns", len(frame.columns))
        missing = frame.isna().sum()
        gaps.metric("Missing values", f"{missing.sum():,}")
        column_profile(frame, missing)
        if missing.any():
            incomplete = frame.isna().any(axis=1)
            with st.expander(f"Review incomplete rows ({incomplete.sum():,})"):
                st.caption("Row indices start at zero. This view leaves your original data unchanged.")
                st.dataframe(frame.loc[incomplete], hide_index=False)
        with st.expander("Column statistics"):
            stats = frame.describe(include="all").T

            def format_stat(value):
                if pd.isna(value):
                    return "—"
                if isinstance(value, float):
                    return f"{value:,.2f}".rstrip("0").rstrip(".")
                return str(value)

            st.dataframe(stats.map(format_stat))
        with st.expander("Preview rows shared with the model"):
            st.dataframe(frame.head(20), hide_index=True)
    with st.form("insights"):
        heading("Business analysis")
        prompt = st.text_area(
            "What would you like to know?",
            "Summarize the most important patterns and comparisons in this dataset.",
        )
        st.caption(
            "Generating insights sends your question and up to 20 rows (12,000 characters) to the AI provider."
        )
        if st.form_submit_button(
            "Generate insights", type="primary", icon=":material/auto_awesome:", key="generate"
        ):
            if not prompt.strip():
                st.info("Enter an analysis question.")
            elif not api_key:
                st.info("Add an API key in AI settings to generate insights.")
            else:
                with st.spinner("Analyzing sample…"):
                    try:
                        state.analysis = (prompt, generate_insights(model(), prompt, frame))
                    except Exception:  # noqa: BLE001 - provider errors can include credentials
                        st.error("Analysis failed. Check your API key, model access and connection.")
    if "analysis" in state:
        question, answer = state.analysis
        st.text(question)
        st.text(answer)
        st.download_button("Download analysis", f"{question}\n\n{answer}", "insights.txt", "text/plain")


st.html(f"<style>{stylesheet()}</style>")
state.setdefault("page", AGENT)
if "result" not in state:
    example(next(iter(EXAMPLES)))
state.setdefault(
    "question",
    ""
    if state.result.title == "Custom query"
    else EXAMPLES.get(state.result.title, (state.result.title,))[0],
)
api_key = navbar()
if state.page == AGENT:
    agent()
else:
    with st.container(key="hero"):
        header()
        data = select_source()
    if state.page == ANALYZER:
        analyzer(data)
    else:
        wizard(data)
