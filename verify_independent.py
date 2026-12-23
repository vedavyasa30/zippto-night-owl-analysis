"""Independent stdlib cross-check directly from the attached archive."""
import csv, io, zipfile, json, collections, datetime as dt, sys
from pathlib import Path
root=Path(__file__).resolve().parent
archive=Path(sys.argv[1]) if len(sys.argv)>1 else root/"data/source.zip"
z=zipfile.ZipFile(archive)
names={Path(n).name:n for n in z.namelist()}
def read(name):
    return list(csv.DictReader(io.TextIOWrapper(z.open(names[name]),encoding="utf-8-sig",newline="")))
def obj(name): return json.loads(z.read(names[name]))
raw=read("orders.csv"); stores=read("stores.csv"); assignment=read("experiment_assignment.csv")
cost=obj("cost_sheet.json")
rider={int(r["hour"]):float(r["rider_cost_per_order"]) for r in read("cost_rider_by_hour.csv")}
aliases={"blr":"Bengaluru","bangalore":"Bengaluru","bengaluru":"Bengaluru",
 "bombay":"Mumbai","mumbai":"Mumbai","gurgaon":"Gurugram","gurugram":"Gurugram",
 "hyd":"Hyderabad","hyderabad":"Hyderabad"}
ist=dt.timezone(dt.timedelta(hours=5,minutes=30))
launch=dt.datetime(2026,9,28,tzinfo=ist)
def timestamp(s):
    t=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
    return t.astimezone(ist) if t.tzinfo else t.replace(tzinfo=ist)
unique={}
for r in raw:
    key=r["order_id"]
    if key not in unique or (r["source_system"]=="app" and unique[key]["source_system"]!="app"):
        unique[key]=r
clean=[r for r in unique.values() if r["is_test"].lower()!="true"]
delivered={r["order_id"]:r for r in clean if r["status"]=="DELIVERED"}
refunds=collections.defaultdict(float)
for r in clean:
    if r["status"]=="REFUNDED":
        k=r["order_id"].removesuffix("-R")
        assert k in delivered
        refunds[k]-=float(r["gmv"])
post=[]
for k,r in delivered.items():
    t=timestamp(r["created_at"])
    if t<launch: continue
    post.append(dict(id=k,customer=r["customer_id"],store=r["store_id"],
        city=aliases[r["city"].strip().lower()],time=t,night=t.hour<4,
        gmv=float(r["gmv"]),refund=refunds[k],discount=float(r["discount"]),
        fee=float(r["delivery_fee"]),ontime=float(r["delivered_minutes"])<=float(r["promised_minutes"])))
night=[r for r in post if r["night"]]
day=[r for r in post if not r["night"]]
sn=collections.Counter((r["store"],r["time"].date()) for r in night)
enabled=[s for s in stores if s["night_enabled"].lower()=="true"]
empty=collections.Counter()
end=max(r["time"].date() for r in post)
for s in enabled:
    for i in range((end-launch.date()).days+1):
        date=launch.date()+dt.timedelta(days=i)
        if not sn[s["store_id"],date]: empty[s["city"]]+=1
city_n=collections.Counter(r["city"] for r in night)
fixed=cost["night_store_cost_per_store_per_night_inr"]
for r in post:
    store=0
    if r["night"]:
        store=fixed/sn[r["store"],r["time"].date()]+fixed*empty[r["city"]]/city_n[r["city"]]
    r["margin"]=cost["gross_margin_on_goods"]*(r["gmv"]-r["discount"])+r["fee"]-rider[r["time"].hour]-cost["packaging_cost_per_order"]-store
mean=lambda rows,key:sum(r[key] for r in rows)/len(rows)
net=collections.defaultdict(float); cm=collections.defaultdict(list)
for r in post:
    net[r["city"]]+=r["gmv"]-r["refund"]
    if r["night"]: cm[r["city"]].append(r["margin"])
users=collections.Counter(r["customer"] for r in night)
groups={r["customer_id"]:r["experiment_group"] for r in assignment}
sizes=collections.Counter(groups.values())
ng=collections.Counter(groups[r["customer"]] for r in night)
rates={g:ng[g]/sizes[g] for g in sizes}
actual={
 "Q01":len(delivered),"Q02":dict(sorted(net.items(),key=lambda x:-x[1])),
 "Q03":100*len(night)/len(post),"Q04":{p:mean(v,"gmv") for p,v in [("Night",night),("Day",day)]},
 "Q05":{p:100*mean(v,"ontime") for p,v in [("Night",night),("Day",day)]},
 "Q06":{p:mean(v,"margin") for p,v in [("Night",night),("Day",day)]},
 "Q07":min(cm,key=lambda k:sum(cm[k])/len(cm[k])),
 "Q07_margin":min(sum(v)/len(v) for v in cm.values()),
 "Q08":100*sum(v>=2 for v in users.values())/len(users),
 "Q09":{p:100*sum(r["refund"] for r in v)/sum(r["gmv"] for r in v) for p,v in [("Night",night),("Day",day)]},
 "Q10":len(raw)-len(unique),"Q11":sum(r["created_at"].endswith("Z") for r in raw),
 "Q12":{**rates,"lift_pct":100*(rates["free_delivery"]/rates["control"]-1)},
 "store_nights":len(enabled)*((end-launch.date()).days+1),"empty_store_nights":sum(empty.values())}
prior=json.loads((root/"results/answers.json").read_text())
checks={
 "Q01":abs(actual["Q01"]-prior["Q01"][0]["delivered_orders"]),
 "Q02":max(abs(actual["Q02"][r["city"]]-r["net_gmv"]) for r in prior["Q02"]),
 "Q03":abs(actual["Q03"]-prior["Q03"][0]["night_pct"]),
 "Q07":0 if actual["Q07"]==prior["Q07"][0]["city"] else 1,
 "Q07_margin":abs(actual["Q07_margin"]-prior["Q07"][0]["margin_per_night_order"]),
 "Q08":abs(actual["Q08"]-prior["Q08"][0]["repeat_pct"]),
 "Q10":abs(actual["Q10"]-prior["Q10"][0]["duplicate_order_rows"]),
 "Q11":abs(actual["Q11"]-prior["Q11"][0]["utc_raw_rows"]),
 "Q12_lift":abs(actual["Q12"]["lift_pct"]-prior["Q12"][2]["lift_pct"])}
for q,col in [("Q04","aov"),("Q05","ontime_pct"),("Q06","margin_per_order"),("Q09","refund_pct")]:
    checks[q]=max(abs(actual[q][r["period"]]-r[col]) for r in prior[q])
for r in prior["Q12"][:2]:
    checks["Q12_"+r["experiment_group"]]=abs(r["orders_per_user"]-rates[r["experiment_group"]])
assert all(v<0.0051 for v in checks.values()),checks
print(json.dumps({"independent_results":actual,"absolute_differences_from_rounded_SQL":checks},indent=2))
