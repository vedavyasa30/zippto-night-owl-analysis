"""Generate the report PDF. Requires reportlab."""
from pathlib import Path
import json, re, textwrap, csv
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit

root=Path(__file__).resolve().parent
out=root/"results"
load=lambda name:json.loads((out/name).read_text(encoding="utf-8"))
a=load("audit.json"); m=load("metrics.json"); e=load("experiment.json"); ans=load("answers.json")
W,H=A4
c=canvas.Canvas(str(root/"Night_Owl_Report.pdf"),pagesize=A4)
c.setTitle("Zippto Night Owl | Decision report")
navy="#17324a"; teal="#087e83"; muted="#52687c"; light="#eaf2f4"; ink="#20384c"
def color(x): c.setFillColor(HexColor(x))
def txt(x,y,s,size=10,font="Helvetica",col=ink):
    color(col); c.setFont(font,size); c.drawString(x,H-y,s)
def rect(x,y,w,h,col):
    color(col); c.roundRect(x,H-y-h,w,h,6,stroke=0,fill=1)
def para(y,s,width=505,size=10,leading=15,x=44,col=ink):
    for line in simpleSplit(s,"Helvetica",size,width):
        txt(x,y,line,size,col=col); y+=leading
    return y
def head(n,k,title,sub):
    rect(0,0,W,8,teal)
    txt(44,37,"ZIPPTO  /  NIGHT OWL",9,"Helvetica-Bold",teal)
    txt(44,72,title,23,"Helvetica-Bold",navy)
    txt(44,94,sub,10,col=muted)
    txt(44,H-24,"ZIPPTO  |  ANALYTICS     /     "+k,8,col=muted)
    txt(W-65,H-24,f"{n:02}",9,"Helvetica-Bold",teal)
def section(y,title):
    txt(44,y,title,13,"Helvetica-Bold",teal); return y+20
def table(y,headers,rows,widths):
    x0=44; total=sum(widths)
    rect(x0,y-13,total,22,navy)
    x=x0
    for v,w in zip(headers,widths): txt(x+6,y+1,str(v),8,"Helvetica-Bold","#ffffff"); x+=w
    y+=19
    for i,row in enumerate(rows):
        if i%2==0: rect(x0,y-12,total,20,light)
        x=x0
        for v,w in zip(row,widths): txt(x+6,y,str(v),9); x+=w
        y+=20
    return y+8
def end(): c.showPage()
def ru(x): return f"INR {x:,.2f}"
def pct(x): return f"{100*x:.2f}%"

head(1,"CFO MEMO","CFO memo","Decision brief  |  28 September–22 November 2026  |  IST")
rect(44,115,507,75,light)
txt(58,138,"Decision",12,"Helvetica-Bold",teal)
para(158,"End blanket free night delivery. Keep a tightly scoped, fee-paying pilot and test pricing or minimum baskets before expanding.",474,11,16,58)
y=220
for title,body in [
 ("1  /  Nights lose money","Night contribution is INR -21.52 per order versus INR 97.17 by day. Across 29,343 night orders, the loss is INR 631,513 after INR 2,060,800 in store costs."),
 ("2  /  The subsidy buys volume at a cost","Free delivery raised night orders per assigned user from 0.650 to 0.747 (+14.86%). All-period contribution per assigned user fell INR 14.16, 95% CI INR -20.39 to -7.93."),
 ("3  /  The response fades","Night conversion was 21.53% versus 21.18%, with a 95% CI for the difference of -0.43 to +1.14 percentage points. Weekly order lift fell from 36.6% in week 1 to approximately zero in week 8.")]:
    y=section(y,title); y=para(y,body)+24
y=section(y,"Risks and next test")
para(y,"The experiment randomised the fee, not night availability. Habit and long-term retention remain unproven. Shared store costs are allocated to orders and may not be avoidable immediately. Test a smaller footprint and fee or basket thresholds, prioritising Hyderabad and Gurugram for cost review. Track incremental total margin and 4-week retention.")
end()

head(2,"DATA QUALITY","Cleaning audit","Raw rows reconciled to delivered orders  |  all 16 weeks")
y=125
y=table(y,["Stage","Rows","Treatment"],[
 ("Raw",f"{a['raw_rows']:,}","Input orders.csv"),
 ("Deduplicate",f"{a['after_dedup']:,}","Remove 3,702 repeated order IDs"),
 ("Exclude tests",f"{a['after_test']:,}","Remove 900 unique test rows"),
 ("Separate refunds",f"{a['refund_rows']:,}","Negative rows linked by -R suffix"),
 ("Exclude cancelled",f"{a['cancelled']:,}","No delivered order"),
 ("Delivered",f"{a['delivered_clean']:,}","One row per delivered order")],[123,94,290])
y=section(y+12,"Issues and fixes")
for body in [
 f"Duplicates include {a['exact_duplicate_rows']:,} exact repeats and {a['duplicate_order_rows']-a['exact_duplicate_rows']:,} other repeated IDs. Prefer the app record, then keep the first remaining row. Raw test rows: {a['test_raw_rows']:,}.",
 f"City spelling and case affected {a['city_noncanonical_raw_rows']:,} raw rows. Trim and map BLR/Bangalore to Bengaluru, Bombay to Mumbai, Gurgaon to Gurugram and Hyd to Hyderabad. Case variants map to the same canonical city.",
 f"Convert {a['utc_raw_rows']:,} Z-stamped legacy rows from UTC to IST. App timestamps are already IST. Ignoring the offset changes night classification for {a['utc_rows_changing_night_class']:,} raw rows and launch classification for {a['utc_rows_changing_launch_class']:,}.",
 f"All {a['refunds_linked']:,} cleaned refund rows linked to a delivered order. Attribute refund GMV to the original order's time and city. Refunds do not count as new orders. No delivered durations were missing.",
 "Launch begins 28 Sep 00:00 IST. Night is 00:00 inclusive to 04:00 exclusive. The delivered analysis ends 22 Nov 23:59 IST. All metrics use the original delivered order timestamp."]:
    y=para(y,body)+13
end()

head(3,"UNIT ECONOMICS","Night unit economics","Since launch  |  INR per delivered order unless stated")
y=123
with (out/"economics_period.csv").open(encoding="utf-8") as f: ep={r["period"]:r for r in csv.DictReader(f)}
def ev(k,p): return float(ep[p][k])
rows=[(label,f"{ev(key,'Night'):,.2f}",f"{ev(key,'Day'):,.2f}") for label,key in [
 ("GMV","gmv_per_order"),("Discount","discount_per_order"),("Delivery fee","delivery_fee_per_order"),
 ("Net revenue","revenue_per_order"),("Rider","rider_cost_per_order"),("Packaging","pack_cost_per_order"),
 ("Night store cost","store_cost_per_order"),("Contribution","margin_per_order")]]
y=table(y,["Build-up","Night","Day"],rows,[235,136,136])
y=para(y,"Net revenue = 22% x (GMV - discount) + delivery fee, per the cost sheet. Subtract rider, packaging and night-store costs. Refunds reduce net GMV separately. Applying 22% to refunded GMV as an additional sensitivity lowers night margin by INR 2.84 and day margin by INR 2.29 per order.")+12
y=section(y,"City night contribution")
y=table(y,["City","Margin / night order"],[(k,ru(v)) for k,v in m["night_city_margin"].items()],[250,257])
y=para(y,"All 16 night-enabled stores incur INR 2,300 for each of 56 nights. There were 896 store-nights and zero with no orders. Allocate each occupied store-night cost to its orders. If a store-night is empty, pool its cost across city night orders. Day orders carry no night-store cost.")+10
y=section(y,"Hour bands")
para(y,"The complete city x hour-band build-up is in results/economics_band_city.csv. The same allocation reconciles to the period totals above. The highest-volume night hour is 00:00–01:00 with 12,281 orders.")
end()

head(4,"EXPERIMENT","Free delivery readout","Intent to treat  |  42,000 assigned users  |  8 weeks")
y=124
y=para(y,f"Free: {e['n_free']:,} users. Control: {e['n_control']:,}. Sample-ratio test against 50:50 p={e['srm_p']:.3f}; city balance p={e['city_balance_p']:.3f}. Pre-launch orders per user were {e['pre_orders']['free']:.3f} and {e['pre_orders']['control']:.3f}, p={e['pre_orders']['p']:.3f}.")+10
y=section(y,"Free minus control")
def row(label,k,scale=1,fmt=".2f"):
    v=e[k]; f=lambda z:format(z*scale,fmt)
    p="<0.001" if v["p"]<.001 else f"{v['p']:.3f}"
    return [label,f(v["free"]),f(v["control"]),f"{f(v['difference'])} [{f(v['ci'][0])}, {f(v['ci'][1])}]",p]
y=table(y,["Metric","Free","Control","Difference [95% CI]","p"],[
 row("Night conversion %","night_converted",100),row("Night orders / user","night_n",1,".3f"),
 row("All orders / user","all_n",1,".3f"),row("Night AOV, INR","night_gmv_per_order"),
 row("Night margin / order","night_margin_per_order"),row("All margin / user","all_margin"),
 row("All AOV, INR","all_gmv_per_order"),row("All margin / order","all_margin_per_order")],
 [119,60,65,190,73])
lo,hi=e["night_frequency_lift_ci"]
y=para(y,f"Night frequency lift is 14.86% (95% CI {100*lo:.2f}% to {100*hi:.2f}%). Users with zero orders remain in the denominator. Conversion and frequency use user-level Welch intervals. AOV and margin per order use a user-cluster delta method. Intervals are unadjusted for multiple comparisons.")+12
y=section(y,"Novelty check")
y=para(y,f"Weekly lift fell from 36.6% in week 1 to -0.03% in week 8. The difference in average weekly treatment effects, weeks 5–8 minus weeks 1–2, is -0.0191 orders per user (95% CI -0.0241 to -0.0141, p < 0.001). This suggests decay during the trial. It does not establish retention after the fee returns.")+10
d=e["all_direct_margin"]
para(y,f"Excluding allocated fixed store costs, all-order contribution per assigned user differs by INR {d['difference']:.2f} (95% CI {d['ci'][0]:.2f} to {d['ci'][1]:.2f}). Shared capacity can affect uncertainty. No availability holdout exists for estimating the causal effect of launching nights.")
end()

titles=["Delivered orders","Net GMV by city, ranked","Night share","AOV by period","On-time by period",
        "Contribution per order","Lowest city night margin","Night repeat rate","Refund rate",
        "Duplicate rows removed","Raw UTC rows","Experiment night frequency"]
sql=(root/"answers.sql").read_text(encoding="utf-8")
parts=re.split(r"(?m)^-- Q(\d+)\s*$",sql)
queries={f"Q{int(parts[i]):02}":parts[i+1] for i in range(1,len(parts),2)}
answers=[
 "316,981 delivered orders across 16 weeks.",
 "1 Bengaluru 32,123,771.74 | 2 Mumbai 29,164,027.49 | 3 Gurugram 17,017,372.66 | 4 Hyderabad 16,815,852.52 INR.",
 "16.8904% (29,343 / 173,726).","Night INR 475.08 | Day INR 575.30.",
 "Night 80.3122% | Day 66.5840%.","Night INR -21.52 | Day INR 97.17.",
 "Hyderabad, INR -52.14 per night order.","85.7159% (7,687 / 8,968 customers).",
 "Night 2.7188% | Day 1.8104%.","3,702 repeated order-ID rows.",
 "102,224 raw rows.","Free 0.746706 | Control 0.650129 orders/user | Lift 14.8550%."]
for page in range(3):
    head(5+page,"ANSWER TABLE",f"Answers & SQL  /  {page+1} of 3","SQLite  |  launch=1 means since 28 Sep 00:00 IST")
    y=122
    for n in range(page*4+1,page*4+5):
        key=f"Q{n:02}"
        txt(44,y,key+"  /  "+titles[n-1],12,"Helvetica-Bold",teal); y+=17
        y=para(y,answers[n-1],505,9,13)+5
        lines=[line for line in queries[key].splitlines() if not line.startswith("--") and line.strip()]
        wrapped=[]
        for line in lines: wrapped.extend(textwrap.wrap(line,width=91,break_long_words=False,break_on_hyphens=False))
        rect(44,y-10,507,len(wrapped)*11+10,light)
        for line in wrapped:
            txt(50,y,line,8.2,"Courier",ink); y+=11
        y+=21
    assert y<H-35,(page,y)
    end()

head(8,"METHOD & JUDGMENT","Interpretation & checks","Additional analysis  |  reproducibility notes")
y=125
y=section(y,"AI judgment")
y=para(y,"AI helped draft the normalization, SQL and report. Checks reconciled the raw-to-clean row counts, linked every refund, verified total store costs and reran all 12 SQL answers. One early draft used refund-adjusted GMV in the revenue formula. The cost sheet explicitly specifies GMV minus discount, so the calculation was corrected and the refund treatment is shown as a sensitivity on page 3.")+16
y=section(y,"Do night users order more by day?")
day=load("day_comparison.json")
y=para(y,f"Among post-launch orderers, night users averaged {day['night_users']['day_orders_per_user']:.2f} day orders versus {day['other_post_orderers']['day_orders_per_user']:.2f} for other orderers. Groups contain {day['night_users']['users']:,} and {day['other_post_orderers']['users']:,} customers. This is descriptive. Group membership uses post-launch behaviour and cannot establish causality.")+16
y=section(y,"Four-week demand forecast")
f=load("forecast.json")
y=para(y,f"A trailing-four-week mean forecasts {f['forecast_weeks_9_12'][0]:,.0f} night orders per week for weeks 9–12. In a four-week holdout, the same method trained on weeks 1–4 had MAE {f['holdout_mae']:.1f} and WAPE {100*f['holdout_wape']:.1f}%. This is a baseline under unchanged pricing and footprint. A fee change could shift demand; only one holdout is available.")+16
y=section(y,"Reproduce")
para(y,"Run build.py, run_queries.py, extra.py, make_preview.py and report.py in sequence. The source archive is downloaded from the brief URL. The repository contains SQL, Python, aggregate dashboard data and the report. The Streamlit app uses aggregate data only. See README.md for setup and limitations.")
end()

head(9,"ECONOMICS APPENDIX","City × hour band","Contribution per order  |  INR  |  since launch")
with (out/"economics_band_city.csv").open(encoding="utf-8") as f:
    bands=list(csv.DictReader(f))
cities=["Bengaluru","Mumbai","Gurugram","Hyderabad"]
band_names=sorted({r["band"] for r in bands})
lookup={(r["band"],r["city"]):float(r["margin_per_order"]) for r in bands}
y=table(130,["IST band"]+cities,[(b,)+tuple(f"{lookup[b,city]:,.2f}" if (b,city) in lookup else "—"
    for city in cities) for b in band_names],[91,104,95,108,109])
para(y+15,"Each cell uses the same revenue and cost rules as page 3. The accompanying economics_band_city.csv contains order counts, GMV, discounts, delivery fees, revenue, rider, packaging and store costs, and contribution, both in total and per order.")
end()
c.save()
