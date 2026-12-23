"""Rebuild Zippto analysis from the public brief. Python 3.11+, pandas, numpy, scipy."""
from pathlib import Path
import json, urllib.request, zipfile, sqlite3, itertools
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "results"
DATA.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)
URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
if not (DATA / "orders.csv").exists():
    urllib.request.urlretrieve(URL, DATA / "source.zip")
    with zipfile.ZipFile(DATA / "source.zip") as z:
        for name in z.namelist():
            if Path(name).name in {"orders.csv","customers.csv","stores.csv","riders.csv",
                    "experiment_assignment.csv","cost_sheet.json","cost_rider_by_hour.csv"}:
                (DATA / Path(name).name).write_bytes(z.read(name))
raw = pd.read_csv(DATA / "orders.csv")
stores = pd.read_csv(DATA / "stores.csv")
assignment = pd.read_csv(DATA / "experiment_assignment.csv")
cost = json.loads((DATA / "cost_sheet.json").read_text())
rider = pd.read_csv(DATA / "cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
city_map = {"bengaluru":"Bengaluru","bangalore":"Bengaluru","blr":"Bengaluru",
            "mumbai":"Mumbai","bombay":"Mumbai","gurugram":"Gurugram","gurgaon":"Gurugram",
            "hyderabad":"Hyderabad","hyd":"Hyderabad"}
audit = {"raw_rows":len(raw), "utc_raw_rows":int(raw.created_at.str.endswith("Z").sum()),
         "exact_duplicate_rows":int(raw.duplicated().sum()),
         "duplicate_order_rows":int(raw.order_id.duplicated().sum()),
         "test_raw_rows":int(raw.is_test.sum()),
         "city_noncanonical_raw_rows":int((raw.city != raw.city.str.strip().str.lower().map(city_map)).sum())}
for k,v in raw.status.value_counts().items(): audit["raw_status_"+str(k).lower()]=int(v)
city_audit = raw.groupby("city").size().rename("raw_rows").reset_index()
city_audit["canonical"] = city_audit.city.str.strip().str.lower().map(city_map)
city_audit.to_csv(OUT/"city_audit.csv",index=False)
raw["city"] = raw.city.str.strip().str.lower().map(city_map)
assert raw.city.notna().all()
# Parse every timestamp as an instant. Naive app timestamps are IST.
utc = raw.created_at.str.endswith("Z")
assert (utc == raw.source_system.eq("legacy_pos")).all()
raw["ts"] = pd.to_datetime(raw.created_at.where(utc), format="mixed", utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
raw.loc[~utc,"ts"] = pd.to_datetime(raw.loc[~utc,"created_at"], format="mixed")
assert raw.ts.notna().all()
naive = pd.to_datetime(raw.created_at.str.removesuffix("Z"),format="mixed")
audit["utc_rows_changing_night_class"] = int((utc & (naive.dt.hour.lt(4) != raw.ts.dt.hour.lt(4))).sum())
audit["utc_rows_changing_launch_class"] = int((utc & (naive.ge("2026-09-28") != raw.ts.ge("2026-09-28"))).sum())
# The app record is the preferred representation of the same order.
raw["priority"] = raw.source_system.ne("app").astype(int)
dedup = raw.sort_values("priority", kind="stable").drop_duplicates("order_id").copy()
audit["after_dedup"] = len(dedup)
audit["test_after_dedup"] = int(dedup.is_test.sum())
clean = dedup[~dedup.is_test].copy()
audit["after_test"] = len(clean)
audit["cancelled"] = int(clean.status.eq("CANCELLED").sum())
audit["refund_rows"] = int(clean.status.eq("REFUNDED").sum())
orders = clean[clean.status.eq("DELIVERED")].copy()
refunds = clean[clean.status.eq("REFUNDED")].copy()
refunds["original_id"] = refunds.order_id.str.removesuffix("-R")
assert refunds.original_id.isin(orders.order_id).all()
refund_amt = -refunds.groupby("original_id").gmv.sum()
orders["refund"] = orders.order_id.map(refund_amt).fillna(0)
orders["net_gmv"] = orders.gmv - orders.refund
orders["hour"] = orders.ts.dt.hour
orders["date"] = orders.ts.dt.normalize()
orders["launch"] = orders.ts.ge(pd.Timestamp("2026-09-28"))
orders["night"] = orders.hour.lt(4)
orders["period"] = np.where(orders.night,"Night","Day")
orders["week"] = ((orders.date - pd.Timestamp("2026-09-28")).dt.days // 7 + 1).astype(int)
orders["band"] = pd.cut(orders.hour, [-1,0,1,2,3,5,11,17,21,23],
    labels=["00–01","01–02","02–03","03–04","04–06","06–12","12–18","18–22","22–24"]).astype(str)
orders["ontime"] = orders.delivered_minutes.le(orders.promised_minutes)
orders["group"] = orders.customer_id.map(assignment.set_index("customer_id").experiment_group).fillna("unassigned")
orders["revenue"] = cost["gross_margin_on_goods"] * (orders.gmv - orders.discount) + orders.delivery_fee
orders["rider_cost"] = orders.hour.map(rider)
orders["pack_cost"] = cost["packaging_cost_per_order"]
orders["store_cost"] = 0.0
post = orders[orders.launch]
dates = pd.date_range("2026-09-28", "2026-11-22")
enabled = stores[stores.night_enabled]
grid = enabled.merge(pd.DataFrame({"date":dates}), how="cross")
counts = post[post.night].groupby(["store_id","date"]).size().rename("n").reset_index()
grid = grid.merge(counts, on=["store_id","date"], how="left")
grid["n"] = grid.n.fillna(0)
fixed = cost["night_store_cost_per_store_per_night_inr"]
audit["store_nights"] = len(grid)
audit["empty_store_nights"] = int(grid.n.eq(0).sum())
audit["night_orders_at_disabled_stores"] = int((post.night & ~post.store_id.isin(enabled.store_id)).sum())
assert audit["night_orders_at_disabled_stores"] == 0
# Allocate each occupied store-night to its orders. Pool empty-night costs by
# city across that city's night orders to retain all fixed costs in the P&L.
occupied = grid[grid.n.gt(0)].set_index(["store_id","date"]).n
nightmask = orders.launch & orders.night
idx = pd.MultiIndex.from_frame(orders.loc[nightmask,["store_id","date"]])
orders.loc[nightmask,"store_cost"] = fixed / occupied.reindex(idx).to_numpy()
empty_cost = grid[grid.n.eq(0)].groupby("city").size() * fixed
city_n = orders[nightmask].groupby("city").size()
orders.loc[nightmask,"store_cost"] += orders.loc[nightmask,"city"].map(empty_cost / city_n).fillna(0)
orders["margin"] = orders.revenue - orders.rider_cost - orders.pack_cost - orders.store_cost
assert abs(orders.store_cost.sum() - len(grid)*fixed) < 0.01
audit.update({"delivered_clean":len(orders),"delivered_since_launch":int(orders.launch.sum()),
    "refunds_linked":len(refunds),"unlinked_refunds":0,
    "delivered_missing_duration":int(orders.delivered_minutes.isna().sum()),
    "last_delivered_ist":str(orders.ts.max())})
(OUT/"audit.json").write_text(json.dumps(audit,indent=2),encoding="utf-8")
p = orders[orders.launch].copy()
# SQLite stores a row per delivered order. Refunds are already joined by ID.
db = sqlite3.connect(OUT/"analysis.sqlite")
cols = ["order_id","customer_id","city","store_id","ts","launch","night","period","week","band",
        "gmv","refund","net_gmv","discount","delivery_fee","ontime","revenue","rider_cost",
        "pack_cost","store_cost","margin","group"]
sq = orders[cols].copy()
sq["ts"] = sq.ts.astype(str)
sq.to_sql("orders",db,if_exists="replace",index=False)
assignment.to_sql("assignment",db,if_exists="replace",index=False)
raw[["order_id","created_at"]].to_sql("raw_orders",db,if_exists="replace",index=False)
pd.DataFrame([audit]).to_sql("audit",db,if_exists="replace",index=False)
db.close()
# Public dashboard contains only aggregates. Every combination of filters is
# precomputed so distinct-customer repeat rates remain correct at each slice.
dimensions = ["city","band","week","group"]
rows = []
for bits in itertools.product([False,True],repeat=4):
    keys = [k for k,b in zip(dimensions,bits) if b]
    # period is always included, then overall period can be computed separately.
    for period in ["All","Night","Day"]:
        s = p if period == "All" else p[p.period.eq(period)]
        groupkeys = keys
        if keys:
            grp = s.groupby(keys,observed=True,dropna=False)
            agg = grp.agg(orders=("order_id","size"),gmv=("gmv","sum"),net_gmv=("net_gmv","sum"),
                margin=("margin","sum"),ontime=("ontime","sum"))
            cust = s.groupby(keys+["customer_id"],observed=True).size().rename("n").reset_index()
            rep = cust.assign(repeat=cust.n.ge(2)).groupby(keys,observed=True).agg(
                customers=("n","size"),repeaters=("repeat","sum"))
            agg = agg.join(rep).reset_index()
        else:
            counts_c = s.groupby("customer_id").size()
            agg = pd.DataFrame([dict(orders=len(s),gmv=s.gmv.sum(),net_gmv=s.net_gmv.sum(),
                margin=s.margin.sum(),ontime=s.ontime.sum(),customers=len(counts_c),repeaters=counts_c.ge(2).sum())])
        for k in dimensions:
            if k not in keys: agg[k] = "All"
        agg["period"] = period
        rows.extend(agg.to_dict("records"))
cube = pd.DataFrame(rows)
cube.to_csv(OUT/"dashboard.csv",index=False,float_format="%.6f")
def summary(s):
    return dict(n=len(s),gmv=float(s.gmv.sum()),refund=float(s.refund.sum()),
        aov=float(s.gmv.mean()),ontime=float(s.ontime.mean()),margin=float(s.margin.mean()))
metrics = {k:summary(v) for k,v in p.groupby("period")}
metrics["all_delivered"] = len(orders)
metrics["city"] = p.groupby("city").net_gmv.sum().sort_values(ascending=False).to_dict()
metrics["night_city_margin"] = p[p.night].groupby("city").margin.mean().sort_values().to_dict()
metrics["night_repeat"] = float(p[p.night].groupby("customer_id").size().ge(2).mean())
metrics["night_share"] = float(p.night.mean())
metrics["duplicates"] = audit["duplicate_order_rows"]
metrics["utc"] = audit["utc_raw_rows"]
# ITT: one row per assigned customer, including non-orderers.
u = assignment.set_index("customer_id")[["experiment_group"]].copy()
pre = orders[~orders.launch].groupby("customer_id").size()
u["pre_orders"] = u.index.map(pre).fillna(0)
u["city"] = u.index.map(pd.read_csv(DATA/"customers.csv").set_index("customer_id").city)
for label, frame in [("all",p),("night",p[p.night]),("day",p[~p.night])]:
    g = frame.assign(direct_margin=frame.margin+frame.store_cost).groupby("customer_id").agg(
        n=("order_id","size"),gmv=("gmv","sum"),margin=("margin","sum"),direct_margin=("direct_margin","sum"))
    for col in ["n","gmv","margin","direct_margin"]:
        u[label+"_"+col] = u.index.map(g[col]).fillna(0)
    u[label+"_converted"] = u[label+"_n"].gt(0).astype(int)
def compare(a,b):
    # Welch test and 95% CI for difference of independent user means.
    test = stats.ttest_ind(a,b,equal_var=False)
    se = np.sqrt(a.var(ddof=1)/len(a) + b.var(ddof=1)/len(b))
    df = (a.var(ddof=1)/len(a)+b.var(ddof=1)/len(b))**2 / (
        (a.var(ddof=1)/len(a))**2/(len(a)-1)+(b.var(ddof=1)/len(b))**2/(len(b)-1))
    d = a.mean()-b.mean()
    q = stats.t.ppf(.975,df)
    return {"free":float(a.mean()),"control":float(b.mean()),"difference":float(d),
        "ci":[float(d-q*se),float(d+q*se)],"p":float(test.pvalue),
        "lift":float(d/b.mean()) if b.mean()!=0 else None}
f = u[u.experiment_group.eq("free_delivery")]
c = u[u.experiment_group.eq("control")]
exp = {"n_free":len(f),"n_control":len(c),
       "srm_p":float(stats.chisquare([len(f),len(c)]).pvalue),
       "pre_orders":compare(f.pre_orders,c.pre_orders),
       "city_balance_p":float(stats.chi2_contingency(pd.crosstab(u.city,u.experiment_group))[1])}
for col in ["night_converted","night_n","night_margin","all_converted","all_n","all_margin","day_n",
            "night_direct_margin","all_direct_margin"]:
    exp[col] = compare(f[col],c[col])
# Ratio metrics: user-cluster delta-method CI for difference in ratio of sums.
def ratio(x,y):
    r = x.sum()/y.sum()
    influence = (x-r*y)/y.mean()
    return r, influence.var(ddof=1)/len(x)
for label in ["night","all"]:
    for value in ["gmv","margin"]:
        a,va = ratio(f[label+"_"+value],f[label+"_n"])
        b,vb = ratio(c[label+"_"+value],c[label+"_n"])
        se = np.sqrt(va+vb)
        exp[label+"_"+value+"_per_order"] = {"free":float(a),"control":float(b),
            "difference":float(a-b),"ci":[float(a-b-1.96*se),float(a-b+1.96*se)],
            "p":float(2*stats.norm.sf(abs((a-b)/se)))}
weekly = []
for week, frame in p[p.night].groupby("week"):
    n = frame.groupby("customer_id").size()
    ff = f.index.map(n).fillna(0).to_numpy(dtype=float)
    cc = c.index.map(n).fillna(0).to_numpy(dtype=float)
    weekly.append({"week":int(week),**compare(pd.Series(ff),pd.Series(cc))})
exp["weekly_night_orders_per_user"] = weekly
early = p[p.night & p.week.le(2)].groupby("customer_id").size()
late = p[p.night & p.week.ge(5)].groupby("customer_id").size()
def change(index):
    return index.map(late).fillna(0).to_numpy(dtype=float)/4 - index.map(early).fillna(0).to_numpy(dtype=float)/2
exp["late_minus_early_weekly_effect"] = compare(pd.Series(change(f.index)),pd.Series(change(c.index)))
# Delta-method interval for relative night frequency lift.
nf,nc=f.night_n,c.night_n
mf,mc=nf.mean(),nc.mean()
se_lift=np.sqrt(nf.var(ddof=1)/len(nf)/mc**2 + mf**2*nc.var(ddof=1)/len(nc)/mc**4)
exp["night_frequency_lift_ci"]=[float(mf/mc-1-1.96*se_lift),float(mf/mc-1+1.96*se_lift)]
(OUT/"metrics.json").write_text(json.dumps(metrics,indent=2),encoding="utf-8")
(OUT/"experiment.json").write_text(json.dumps(exp,indent=2),encoding="utf-8")
print(json.dumps({"audit":audit,"metrics":metrics,"experiment":exp},indent=2))
