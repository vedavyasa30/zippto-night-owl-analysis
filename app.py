"""Streamlit dashboard. Run: streamlit run app.py"""
from pathlib import Path
import json
import pandas as pd
import streamlit as st
from ask_data import answer

st.set_page_config(page_title="Zippto | Night Owl",page_icon="🌙",layout="wide")
cube=pd.read_csv(Path(__file__).parent/"results/dashboard.csv",dtype={"week":str})
st.title("Zippto · Night Owl")
st.caption("Delivered orders | 28 Sep–22 Nov 2026 | IST | INR")
st.sidebar.download_button("Download decision report",data=(Path(__file__).parent/"Night_Owl_Report.pdf").read_bytes(),
    file_name="Night_Owl_Report.pdf",mime="application/pdf")
st.sidebar.header("Filters")
dims=["city","band","week","group"]
labels={"city":"City","band":"Hour band","week":"Launch week","group":"Experiment group"}
selected={}
for d in dims:
    values=sorted(str(v) for v in cube[d].unique() if str(v)!="All")
    if d=="week": values=sorted(values,key=lambda x:int(float(x)))
    selected[d]=st.sidebar.selectbox(labels[d],["All"]+values)
period=st.sidebar.selectbox("Period",["All","Night","Day"])
def sliced(filters,period):
    mask=cube.period.eq(period)
    for d,v in filters.items():
        vals=cube[d].astype(str)
        if d=="week": vals=vals.str.replace(r"\.0$","",regex=True)
        mask &= vals.eq(v)
    return cube[mask]
row=sliced(selected,period)
if row.empty:
    st.info("No delivered orders match this selection.")
    st.stop()
r=row.iloc[0]
metrics=[("Orders",f"{r.orders:,.0f}"),("GMV",f"INR {r.gmv:,.0f}"),
 ("AOV",f"INR {r.gmv/r.orders:,.2f}"),("Margin / order",f"INR {r.margin/r.orders:,.2f}"),
 ("Repeat rate",f"{100*r.repeaters/r.customers:.1f}%"),("On time",f"{100*r.ontime/r.orders:.1f}%")]
for col,(label,value) in zip(st.columns(6),metrics): col.metric(label,value)
st.caption("Repeat rate is the share of customers with 2+ delivered orders in the selected slice. Margin includes allocated night-store costs.")
available=[d for d in dims if selected[d]=="All"]
if available:
    dim=st.selectbox("Drill down by",available,format_func=lambda x:labels[x])
    filters={**selected}
    candidates=[]
    for v in sorted(str(x) for x in cube[dim].unique() if str(x)!="All"):
        if dim=="week": v=v.removesuffix(".0")
        part=sliced({**filters,dim:v},period)
        if not part.empty: candidates.append({**part.iloc[0].to_dict(),"label":v})
    if candidates:
        t=pd.DataFrame(candidates)
        t["AOV"]=t.gmv/t.orders
        t["Margin / order"]=t.margin/t.orders
        t["Repeat %"]=100*t.repeaters/t.customers
        t["On time %"]=100*t.ontime/t.orders
        st.bar_chart(t.set_index("label")[["orders"]])
        st.dataframe(t[["label","orders","gmv","AOV","Margin / order","Repeat %","On time %"]],
                     hide_index=True,width="stretch")
        st.caption("Select a value in the sidebar to drill into its next dimension.")
else:
    st.info("Clear a filter to view a breakdown.")
st.divider()
st.subheader("Ask the data")
st.caption("Answers use the selected filters unless your question specifies a city, week, period or group.")
if "messages" not in st.session_state: st.session_state.messages=[]
for message in st.session_state.messages:
    with st.chat_message(message["role"]): st.markdown(message["content"])
question=st.chat_input("e.g. Night margin in Hyderabad, week 3")
if question:
    reply=answer(question,cube,selected,period)
    st.session_state.messages.extend([{"role":"user","content":question},{"role":"assistant","content":reply}])
    with st.chat_message("user"): st.markdown(question)
    with st.chat_message("assistant"): st.markdown(reply)
st.divider()
st.subheader("Experiment readout")
st.caption("All assigned users, including users with zero orders. This section shows the full experiment.")
experiment=json.loads((Path(__file__).parent/"results/experiment.json").read_text())
freq=experiment["night_n"]; lo,hi=experiment["night_frequency_lift_ci"]
a,b,c=st.columns(3)
a.metric("Night frequency lift",f"{100*freq['lift']:.2f}%")
b.metric("Night conversion difference",f"{100*experiment['night_converted']['difference']:.2f} pp")
c.metric("Contribution / user difference",f"INR {experiment['all_margin']['difference']:.2f}")
st.caption(f"Frequency lift 95% CI {100*lo:.2f}% to {100*hi:.2f}%. Differences are free minus control.")
weekly=pd.DataFrame(experiment["weekly_night_orders_per_user"]).set_index("week")
st.line_chart(weekly[["free","control"]],x_label="Launch week",y_label="Night orders per assigned user")
