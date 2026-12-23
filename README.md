# Zippto Night Owl

Decision analysis for the midnight-to-04:00 IST grocery launch. The CFO memo is page 1 of [the report](Night_Owl_Report.pdf).

## Submission links

* [Live Streamlit dashboard](https://vedavyasa-zippto-night-owl.streamlit.app/)
* [Decision report and CFO memo](https://github.com/vedavyasa30/zippto-night-owl-analysis/blob/main/Night_Owl_Report.pdf)
* [SQL answers](https://github.com/vedavyasa30/zippto-night-owl-analysis/blob/main/answers.sql)

## What I built

Cleaned and reconciled 16 weeks of orders into a reproducible SQL analysis.  
Measured night contribution and the free-delivery experiment with confidence intervals.  
Built a filterable Streamlit dashboard, data chat and CFO decision report.

## Findings

* Night contribution is INR -21.52 per order, including night-store costs. Day contribution is INR 97.17.
* Free delivery raised night orders per assigned user by 14.86%. The effect faded over the eight weeks, and total contribution per assigned user fell INR 14.16.
* Recommendation is to end blanket free night delivery and test a smaller, fee-paying footprint.

## Run locally

Use Python 3.12. Install dependencies with `python -m pip install -r requirements.txt`.

```text
python build.py
python run_queries.py
python extra.py
python make_preview.py
python report.py
streamlit run app.py
python test_dashboard.py
```

The build downloads the supplied archive on first run. Raw customer and order data and the generated SQLite database are excluded from version control. The dashboard uses precomputed aggregates only. `dashboard_preview.html` is an offline interactive preview. The Streamlit app is in `app.py` and can be deployed from this repository with that entry point.

## Files

* `answers.sql` contains the 12 answers' SQLite queries. `run_queries.py` writes their results to `results/answers.json`.
* `build.py` normalizes timestamps and cities, deduplicates, links refunds, calculates margin, builds the dashboard cube and performs the user-level experiment analysis.
* `results/audit.json` and `results/city_audit.csv` reconcile the cleaning decisions.
* `results/economics_band_city.csv` contains the full unit economics by city and hour band.
* `results/experiment.json` contains estimates, confidence intervals, p-values and weekly effects.
* `results/dashboard.csv` holds aggregate slices for the dashboard filters.
* `ask_data.py` answers supported questions from aggregate slices. It uses a bounded parser and displays the applied scope.
* `test_dashboard.py` checks Streamlit filters, metrics and example questions.
* `verify_independent.py [path-to-source-zip]` cross-checks the SQL answers using standard-library calculations.
* `Night_Owl_Report.pdf` includes the one-page CFO memo, answer table with SQL, methods and AI judgment.

## Definitions and limitations

The analysis uses delivered orders, 28 Sep 2026 00:00 IST as launch, and 00:00–04:00 IST as night. App timestamps are naive IST. Z-stamped legacy timestamps are converted from UTC. Deduplication uses order ID, preferring the app representation. Refunds are negative rows linked to the original ID with the `-R` suffix. They reduce net GMV and are attributed to the original order.

Revenue follows the cost sheet exactly as 22% of (GMV minus discount) plus delivery fee. Margin subtracts hourly rider cost, packaging and night-store costs. Store costs cover every enabled store on every launch night. Occupied store-night costs are divided among their orders. Empty store-night costs, if any, are pooled across the city's night orders. The report includes a refund sensitivity.

Experiment analysis includes every assigned user. Welch intervals compare user-level means. Ratio metrics use the delta method with users as clusters. All intervals are unadjusted. The experiment identifies the effect of the fee offer under the observed shared operating conditions. It does not identify the effect of night availability or long-term habit formation. Dashboard repeat rates are calculated within the selected slice.

Source archive is provided by the brief at the URL embedded in `build.py`.
