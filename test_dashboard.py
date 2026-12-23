"""Run with python test_dashboard.py after installing requirements."""
from pathlib import Path
import pandas as pd
from streamlit.testing.v1 import AppTest
from ask_data import answer
root=Path(__file__).resolve().parent
cube=pd.read_csv(root/"results/dashboard.csv",dtype={"week":str})
filters={k:"All" for k in ["city","band","week","group"]}
assert "29,343" in answer("How many night orders?",cube,filters)
assert "INR -52.14" in answer("Night margin in Hyderabad",cube,filters)
assert "week=3" in answer("Night AOV in Mumbai week 3",cube,filters)
assert "I can answer" in answer("Tell me a joke",cube,filters)
app=AppTest.from_file(str(root/"app.py")).run(timeout=60)
assert not app.exception
assert app.metric[0].value=="173,726"
next(x for x in app.selectbox if x.label=="Period").set_value("Night")
app.run(timeout=60)
assert not app.exception
assert app.metric[0].value=="29,343"
assert app.metric[3].value=="INR -21.52"
next(x for x in app.selectbox if x.label=="City").set_value("Hyderabad")
app.run(timeout=60)
assert not app.exception
assert app.metric[3].value=="INR -52.14"
next(x for x in app.selectbox if x.label=="Launch week").set_value("3")
app.run(timeout=60)
assert not app.exception
print("Dashboard filters, KPI values and data chat passed.")
