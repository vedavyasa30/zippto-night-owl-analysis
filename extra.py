from pathlib import Path
import sqlite3, json
import pandas as pd
root=Path(__file__).resolve().parent
out=root/"results"
db=sqlite3.connect(out/"analysis.sqlite")
p=pd.read_sql_query('SELECT * FROM orders WHERE launch=1',db)
keys=["city","band"]
cols=["gmv","refund","discount","delivery_fee","revenue","rider_cost","pack_cost","store_cost","margin"]
for keys,name in [(["period"],"economics_period"),(["city","period"],"economics_city"),
                  (["city","band"],"economics_band_city"),(["band"],"economics_band")]:
    a=p.groupby(keys,observed=True).agg(orders=("order_id","size"),**{c:(c,"sum") for c in cols}).reset_index()
    for c in cols: a[c+"_per_order"]=a[c]/a.orders
    a.to_csv(out/(name+".csv"),index=False,float_format="%.4f")
night=p[p.night.eq(1)].groupby("week").size().sort_index()
# Simple trailing-four-week mean, checked against the last four weeks.
forecast=float(night.tail(4).mean())
backtest=float(night.iloc[:4].mean())
actual=night.iloc[4:].to_numpy()
forecast_data={"weekly_night_orders":{str(k):int(v) for k,v in night.items()},
 "forecast_weeks_9_12":[round(forecast,1)]*4,
 "holdout_forecast_per_week":backtest,"holdout_actual":list(map(int,actual)),
 "holdout_mae":float(abs(actual-backtest).mean()),
 "holdout_wape":float(abs(actual-backtest).sum()/actual.sum())}
(out/"forecast.json").write_text(json.dumps(forecast_data,indent=2))
pre=pd.read_sql_query("SELECT customer_id,night,launch FROM orders",db)
night_users=set(p[p.night.eq(1)].customer_id)
day=p[p.night.eq(0)].groupby("customer_id").size()
all_users=set(p.customer_id)
bonus={}
for label,users in [("night_users",night_users),("other_post_orderers",all_users-night_users)]:
    bonus[label]={"users":len(users),"day_orders_per_user":float(day.reindex(list(users)).fillna(0).mean())}
(out/"day_comparison.json").write_text(json.dumps(bonus,indent=2))
db.close()
