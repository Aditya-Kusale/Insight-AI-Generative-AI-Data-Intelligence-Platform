# InsightAI

**[Open dashboard](https://insight-ai-aditya.vercel.app/)** · [Run the full Streamlit app](#run-locally)

Explore four sample reports in the public dashboard. Select **Top customers**, inspect the SQL, switch between orders and revenue, or export the rows as CSV. **BI Wizard** shows unique counts and completeness.

**Import CSV** reads UTF-8 files up to 1 MB, 30 columns and 1,000 data rows in this tab. If the sample reports fail to load, you can still import, analyze and export a local CSV. The first column supplies labels. For blank labels, the chart shows the original data row number, counting from 1 after the header. The table and CSV export keep the original cells. The chart ranks nonblank numeric values using their full decimal precision and uses absolute bar lengths with signed values. Bar lengths scale to the largest magnitude in the column, even for values such as `1e-400`. Equal magnitudes have equal bar lengths regardless of label width. Chart labels preserve uploaded decimal precision and scientific notation. Signed values such as `-2.5e-5` stay numeric on export and reimport. Codes such as `001` remain text even when surrounded by spaces. The table retains leading zeros. Switching reports or loading a new CSV returns the results table to the first row and column, even when you change datasets in BI Wizard or Visual Analyzer. Changing the chart measure keeps your place in the table. A failed import keeps the current dataset and its filename visible. BI Wizard and the chart treat cells containing only whitespace as blank. The table and CSV export retain those spaces. Choose **Remove CSV** to clear the upload. If you are viewing a sample report, its selected measure stays in place. While a file loads, **Import CSV** keeps keyboard focus and ignores repeated activation. Switching reports or removing the upload cancels any pending import. Export escapes formula-like cells.

![Public Chinook dashboard](assets/public-dashboard.png)

The browser dashboard uses results from the bundled Chinook database. To refresh them after installing dependencies, run `python build_demo.py` and serve `demo/` with `python -m http.server 8000 --directory demo --bind 127.0.0.1`.

## Full Streamlit app

Explore sales at the Chinook music store, bring your own CSV, and turn the results into charts or a short business report. The sample reports, SQL editor, chart builder and dataset statistics work without an API key.

![Data Agent showing sales by country, a chart and the matching query results](assets/data-agent.png)

## Try a workflow

1. In **Data Agent**, select **Top customers** to see the five largest buyers. Open **Chinook.db** to inspect the tables or **Edit SQL** to change the query. **Export CSV** downloads the current result.
2. Choose **Visualize** to work with the same rows in **Visual Analyzer**. Choose axes and a chart type, or use the PygWalker explorer to build a view by dragging fields.
3. Open **BI Wizard** to check missing values, inspect column statistics and preview the rows available to the model. With a key configured, ask a business question and download the answer as text.

To explore your own data, use **Import CSV** in Visual Analyzer or BI Wizard. Both views share the **Data source** selector. A new successful query selects the latest Chinook result and keeps the uploaded file available. Changing sources clears the previous AI report.

## Run locally

Use Python 3.11 or later. The app and tests were checked on Python 3.12.

```bash
git clone https://github.com/Aditya-Kusale/Insight-AI-Generative-AI-Data-Intelligence-Platform.git
cd Insight-AI-Generative-AI-Data-Intelligence-Platform
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run insight_ai.py
```

On Windows PowerShell, activate the virtual environment with `.venv\Scripts\Activate.ps1`. Run Streamlit from the project root so it picks up `.streamlit/config.toml`. The repository includes the populated `Chinook.db` database and its SQL script.

## Optional AI features

Enter your OpenAI key under **AI settings** to use it for this session. You can choose the model, temperature and top-p setting there. Check the displayed provider before entering credentials.

For a private deployment, set the following in Streamlit Secrets or in an untracked `.streamlit/secrets.toml` file.

```toml
OPENAI_API_KEY = "replace-with-your-key"
selected_base_url = "https://api.openai.com/v1"
```

The lowercase `openai_api_key` setting also works. A session key takes priority. Keep server keys private and restrict access to deployments that use them. Provider calls can incur charges.

- The four built-in reports use local SQL. Other questions in Data Agent send the question and Chinook table definitions to the configured model via LangChain.
- BI Wizard sends the question, row count and a CSV sample of up to 20 rows, capped at 12,000 characters. Review the preview and remove sensitive data before generating a report.
- Check generated SQL and conclusions against the source data, especially when a sample omits rows.

### Inspect missing data

In **BI Wizard**, columns with the most missing values appear first. Each bar shows the percentage of populated rows. **Review incomplete rows** appears when any values are missing and keeps the original row indices. **Column statistics** opens the detailed summary.

## Data limits

Chinook queries use a read-only SQLite connection. The editor accepts a single read query, limits work and loads up to 5,000 rows. For a failed or empty query the previous result stays visible.

Both dashboards trim surrounding spaces from column names and reject blank or duplicate names. For example, `Sales` and ` Sales ` conflict. A failed import keeps the current dataset available.

The Streamlit app accepts UTF-8 CSV text up to 10 MB with a header, at most 150 columns and 100,000 data rows. **Preserve codes and leading zeros** is on by default. It treats columns containing zero-padded integer codes as text and only empty fields as missing. Spaces around codes are ignored during type detection and retained in the imported values. Turn it off for standard pandas inference, which treats labels such as NA as missing and converts 00123 to 123.

Streamlit processes uploads on the app server. The app keeps the current file in session memory. Remove it with **Remove CSV** or end the session. Plotly charts display up to 5,000 rows. CSV export prefixes formula-like text and headings with an apostrophe while keeping numeric values numeric.

## Screenshots

### Visual Analyzer

![Visual Analyzer with a bar chart of revenue by country](assets/visual-analyzer.png)

### BI Wizard

![BI Wizard showing column completeness, unique counts and the analysis form](assets/bi-wizard.png)

## Development

With Playwright installed and the static site running, use `python demo_check.py http://127.0.0.1:8000/` to check all four report downloads, navigation and mobile layouts.

`insight_ai.py` defines the Streamlit views and session state. `data.py` handles SQL, CSV validation and model prompts. `charts.py` builds the Plotly figures. The theme and artwork live in `.streamlit/config.toml` and `assets/`.

Run the regression suite with `python -m unittest -v`. It uses the bundled database and mocked model responses.

### Optional browser checks

With Streamlit running locally, check both desktop and mobile in a second terminal. The suite exercises the local charts, imports a sample CSV, switches data sources and removes the CSV. Set `INSIGHT_URL` to change the local URL.

```sh
python -m pip install playwright
python -m playwright install chromium
python browser_check.py
```

Set `CHROMIUM_PATH` to use an installed Chromium instead of downloading one.

## Author

[Aditya Kusale](https://github.com/Aditya-Kusale) · [LinkedIn](https://www.linkedin.com/in/aditya-kusale/) · [MIT License](LICENSE)
