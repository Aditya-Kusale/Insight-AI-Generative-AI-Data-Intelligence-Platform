"""Run with python -m unittest. No credentials or API calls required."""

import sqlite3
import unittest
from io import BytesIO
from unittest.mock import Mock, patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from charts import build_chart
from data import EXAMPLES, MAX_ROWS, export_csv, generate_insights, query, read_csv


class ReportTests(unittest.TestCase):
    def test_spreadsheet_export(self):
        frame = pd.DataFrame({"=title": ["  +SUM(1)", "@test"], "Amount": [-10, 5]})
        self.assertEqual(export_csv(frame), "'=title,Amount\n'  +SUM(1),-10\n'@test,5\n")
        self.assertEqual(frame.iloc[1, 0], "@test")

    def test_local_examples(self):
        frames = {name: query(name, sql).frame for name, (_, sql) in EXAMPLES.items()}
        self.assertTrue(all(len(frame) for frame in frames.values()))
        self.assertEqual(frames["Sales by country"].Orders.sum(), 412)
        self.assertAlmostEqual(frames["Sales by country"].Revenue.sum(), 2328.60)
        self.assertEqual(len(frames["Top customers"]), 5)

    def test_only_single_read_queries(self):
        for sql in (
            "UPDATE Artist SET Name='x' WHERE 0",
            "PRAGMA database_list",
            "ATTACH ':memory:' AS other",
            "SELECT 1; SELECT 2",
        ):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.Error):
                query("test", sql)
        with self.assertRaises(ValueError):
            query("duplicate", "SELECT 1 AS a, 2 AS a")
        with self.assertRaises(TypeError):
            query("binary", "SELECT CAST(Name AS BLOB), ArtistId FROM Artist")
        result = query("limit", "SELECT * FROM PlaylistTrack")
        self.assertTrue(result.truncated)
        self.assertEqual(len(result.frame), MAX_ROWS)

    def test_import_identifiers_and_missing_values(self):
        file = BytesIO(b"SKU,Region,Units,Price\n00014,NA,10,0.85\n26,EU,,3.75")
        frame = read_csv(file)
        self.assertEqual(frame.SKU.tolist(), ["00014", "26"])
        self.assertEqual(frame.Region[0], "NA")
        self.assertTrue(pd.isna(frame.Units[1]))
        self.assertEqual(frame.Price.sum(), 4.60)
        self.assertIn("00014,NA,10", export_csv(frame))
        standard = read_csv(file, preserve_codes=False)
        self.assertEqual(standard.SKU[0], 14)
        self.assertTrue(pd.isna(standard.Region[0]))

    def test_padded_identifier_round_trip(self):
        source = BytesIO(b"SKU,Sales\n 001 ,-2.5e-5\n 002,10")
        frame = read_csv(source)
        self.assertEqual(frame.SKU.tolist(), [" 001 ", " 002"])
        restored = read_csv(BytesIO(export_csv(frame).encode()))
        pd.testing.assert_frame_equal(restored, frame)
        self.assertEqual(read_csv(source, preserve_codes=False).SKU.tolist(), [1, 2])

    def test_csv_header_validation_precedes_inference(self):
        for preserve in (True, False):
            for header in (b"City,City", b"City, City ", b"City,", b"City,   "):
                with self.subTest(header=header, preserve=preserve), self.assertRaisesRegex(
                    ValueError, "unique|blank"
                ):
                    read_csv(BytesIO(header + b"\nA,1"), preserve_codes=preserve)

    def test_trimmed_headers_preserve_cell_text(self):
        frame = read_csv(BytesIO(b' City , Sales \n 001 ,25'))
        self.assertEqual(list(frame.columns), ["City", "Sales"])
        self.assertEqual(frame.iloc[0]["City"], " 001 ")

    def test_read_csv_and_charts(self):
        frame = read_csv(BytesIO(b"City,Sales\nNorth,40\nSouth,60"))
        for chart in ("Bar", "Line", "Pie", "Histogram", "Scatter"):
            with self.subTest(chart=chart):
                self.assertTrue(build_chart(frame, chart, "City", "Sales").data)
        for bad_csv in (b"City,Sales\n", b"City,Sales\nA,1,2", b"City,Sales\nA\x00B,1"):
            with self.subTest(bad_csv=bad_csv), self.assertRaises(ValueError):
                read_csv(BytesIO(bad_csv))
        with self.assertRaises(ValueError):
            build_chart(frame.assign(Sales=[2, -1]), "Pie", "City", "Sales")

    def test_bounded_ai_sample(self):
        frame = pd.DataFrame({"Item": [f"item{n}" for n in range(21)]})
        model = Mock()
        model.invoke.return_value.content = "Summary"
        self.assertEqual(generate_insights(model, "Describe", frame), "Summary")
        sent = model.invoke.call_args.args[0][-1][1]
        self.assertIn("item19", sent)
        self.assertNotIn("item20", sent)


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file("insight_ai.py", default_timeout=20).run()
        self.assertFalse(self.app.exception)

    def click(self, label):
        next(button for button in self.app.button if button.label == label).click().run()
        self.assertFalse(self.app.exception)

    def test_navigate_local_results(self):
        self.click("Top customers")
        self.assertEqual(len(self.app.dataframe[0].value), 5)
        self.click("Visualize")
        self.assertEqual(len(self.app.dataframe[0].value), 5)
        self.click("BI Wizard")
        self.assertEqual(self.app.metric[0].value, "5")
        self.click("Data Agent")
        self.assertEqual(self.app.text_input(key="question").value, EXAMPLES["Top customers"][0])

    @patch("langchain_openai.ChatOpenAI")
    def test_model_sql_and_insights(self, chat):
        self.app.text_input(key="token").set_value("test-only").run()
        model = chat.return_value
        model.invoke.return_value.content = "```sqlite\nSELECT COUNT(*) AS Artists FROM Artist;\n```"
        self.app.text_input(key="question").set_value("How many artists?")
        self.click("Run query")
        self.assertEqual(self.app.dataframe[0].value["Artists"][0], 275)
        self.click("BI Wizard")
        model.invoke.return_value.content = "The query counted 275 artists."
        self.click("Generate insights")
        self.assertIn("275 artists", self.app.text[-1].value)
        self.click("Data Agent")
        self.click("Popular artists")
        self.click("BI Wizard")
        self.assertNotIn("analysis", self.app.session_state)


if __name__ == "__main__":
    unittest.main()
