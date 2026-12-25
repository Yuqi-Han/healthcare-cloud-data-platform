# Reporting kit

[Excel](docs/lakehouse.xlsx) · [Tableau preview](docs/Lakehouse.twbx) · [Power BI project](docs/Lakehouse-PowerBI.zip)

Open the Tableau package in Desktop. If paths need repair, unzip a copy and reconnect each numbered CSV under Data. Extract the entire Power BI ZIP and open Lakehouse.pbip with its two sibling directories intact. Both previews have five fixed aggregate views. Verify native desktop rendering locally before presenting them. ZIP integrity and XML or JSON parsing do not prove desktop compatibility.

1. Monthly paid dollars should sum to 30,580,329.80.
2. December hold rate should be 4.585 percentage points.
3. The duplicate queue should contain 186 rows.
4. Annual service totals should sum to the first view.
5. The 1-month scan should avoid 91.68% of rows.

For interactive authoring import gold.csv as Gold and batches.csv as Batches. Keep period text and amounts in integer cents. Use a distinct period dimension with one-to-many links to both tables. Use one-way filters, and keep region and service filters on Gold. Never repeat monthly input counts across service rows. Measures.dax and Tableau.txt define ratio-of-sums calculations. Format ratio fields as percentages. The desktop snapshots use already scaled points.
