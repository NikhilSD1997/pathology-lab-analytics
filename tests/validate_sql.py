"""Run the T-SQL analysis queries against DuckDB (translated with sqlglot) and cross-check key numbers with pandas.

pip install duckdb sqlglot pandas
python tests/validate_sql.py
"""
import re, sys
from pathlib import Path
import duckdb, sqlglot, pandas as pd

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
d = root / "data"
con = duckdb.connect()
for t in ["patients", "doctors", "tests", "orders", "order_items"]:
    con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv_auto('{d / (t + '.csv')}')")

sql = (root / "sql/03_analysis_queries.sql").read_text()
sql = sql.replace("@@DATEFIRST", "7").replace("dbo.", "")
blocks = re.split(r"\n-- (Q\d+:[^\n]*)\n", sql)[1:]
results = {}
for title, body in zip(blocks[::2], blocks[1::2]):
    body = body.strip().rstrip(";")
    try:
        duck = sqlglot.transpile(body, read="tsql", write="duckdb")[0]
        df = con.execute(duck).df()
        results[title.split(":")[0]] = df
        print(f"\n### {title}\n{df.to_string(index=False)}")
    except Exception as e:
        print(f"\n### {title}\nFAILED: {e}\n{duck if 'duck' in dir() else ''}")

# ---- pandas cross-checks
o = pd.read_csv(d / "orders.csv", parse_dates=["order_datetime"])
i = pd.read_csv(d / "order_items.csv", parse_dates=["sample_collected_at", "approved_at"])
t = pd.read_csv(d / "tests.csv")
m = i.merge(t, on="test_code")
m["tat_h"] = (m.approved_at - m.sample_collected_at).dt.total_seconds() / 3600
checks = {
    "Q1 revenue": (results["Q1"].net_revenue.sum(), o.net_amount.sum()),
    "Q3 top test count": (results["Q3"].tests_done.iloc[0], i.test_code.value_counts().iloc[0]),
    "Q5 within-target overall": (
        round((results["Q5"].within_target_pct * results["Q5"].tests_done).sum() / results["Q5"].tests_done.sum(), 1),
        round(100 * (m.tat_h <= m.tat_target_hours).mean(), 1)),
    "Q9 patients": (results["Q9"].patients.sum(), o.patient_id.nunique()),
    "Q10 NS1 tests": (results["Q10"].ns1_tests.sum(), (i.test_code == "NS1").sum()),
    "Q10 first week is Monday": (pd.Timestamp(results["Q10"].week_start.iloc[1]).dayofweek, 0),
}
ok = True
for k, (a, b) in checks.items():
    good = abs(float(a) - float(b)) < 0.15
    ok &= good
    print(f"{'PASS' if good else 'FAIL'}  {k}: sql={a} pandas={b}")
print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
