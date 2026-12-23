from pathlib import Path
import json, pandas as pd
root=Path(__file__).resolve().parent
out=root/"results"
a=json.loads((out/"audit.json").read_text())
m=json.loads((out/"metrics.json").read_text())
e=json.loads((out/"experiment.json").read_text())
q=json.loads((out/"answers.json").read_text())
cube=pd.read_csv(out/"dashboard.csv",dtype={"week":str})
assert a["raw_rows"]-a["duplicate_order_rows"]-a["test_after_dedup"]-a["cancelled"]-a["refund_rows"]==a["delivered_clean"]
assert q["Q01"][0]["delivered_orders"]==a["delivered_clean"]
assert sum(x["night_orders"] for x in q["Q12"][:2])==m["Night"]["n"]
assert abs(q["Q12"][2]["lift_pct"]-100*e["night_n"]["lift"])<0.0001
allrow=cube[(cube.city=="All")&(cube.band=="All")&(cube.week=="All")&(cube.group=="All")]
assert int(allrow[allrow.period=="All"].iloc[0].orders)==a["delivered_since_launch"]
assert abs(allrow[allrow.period=="Night"].iloc[0].margin/m["Night"]["n"]-m["Night"]["margin"])<1e-5
econ=pd.read_csv(out/"economics_band_city.csv")
assert abs(econ.store_cost.sum()-a["store_nights"]*2300)<0.1
print("Reconciliation, experiment, dashboard and cost checks passed.")
