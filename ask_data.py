"""Bounded, deterministic questions over the public aggregate cube."""
import re

def answer(question, cube, current, current_period="All"):
    q=question.lower().strip()
    filters=dict(current)
    period=current_period
    for city in ["Bengaluru","Mumbai","Gurugram","Hyderabad"]:
        if re.search(r"\b"+city.lower()+r"\b",q): filters["city"]=city
    if re.search(r"\ball cities\b",q): filters["city"]="All"
    week=re.search(r"\bweek\s*([1-8])\b",q)
    if week: filters["week"]=week.group(1)
    if re.search(r"\ball weeks\b",q): filters["week"]="All"
    if re.search(r"\bfree[ _-]?delivery\b",q): filters["group"]="free_delivery"
    elif re.search(r"\bcontrol\b",q): filters["group"]="control"
    if re.search(r"\bnight\b",q): period="Night"
    elif re.search(r"\bday\b",q): period="Day"
    elif re.search(r"\ball periods\b",q): period="All"
    if re.search(r"\b(aov|average order value|basket)\b",q): metric="AOV"
    elif re.search(r"\b(margin|contribution|profit)\b",q): metric="Margin / order"
    elif re.search(r"\b(repeat|retention)\b",q): metric="Repeat rate"
    elif re.search(r"\bon[ -]?time\b",q): metric="On time"
    elif re.search(r"\bnet gmv\b",q): metric="Net GMV"
    elif re.search(r"\bgmv\b",q): metric="GMV"
    elif re.search(r"\borders?\b",q): metric="Orders"
    else: return "I can answer orders, GMV, net GMV, AOV, margin per order, repeat rate or on-time percentage. Try “night margin in Hyderabad, week 3”."
    mask=cube.period.eq(period)
    for k,v in filters.items():
        col=cube[k].astype(str).str.replace(r"\.0$","",regex=True) if k=="week" else cube[k].astype(str)
        mask &= col.eq(v)
    rows=cube[mask]
    if rows.empty: return "No delivered orders match those filters."
    r=rows.iloc[0]
    values={"Orders":f"{r.orders:,.0f}","GMV":f"INR {r.gmv:,.2f}",
        "Net GMV":f"INR {r.net_gmv:,.2f}","AOV":f"INR {r.gmv/r.orders:,.2f}",
        "Margin / order":f"INR {r.margin/r.orders:,.2f}",
        "Repeat rate":f"{100*r.repeaters/r.customers:.2f}%",
        "On time":f"{100*r.ontime/r.orders:.2f}%"}
    scope=", ".join(f"{k}={v}" for k,v in {**filters,"period":period}.items())
    return f"**{metric}: {values[metric]}**\n\nScope: {scope}."
