from pathlib import Path
import json, pandas as pd
root=Path(__file__).resolve().parent
data=pd.read_csv(root/"results/dashboard.csv",dtype={"week":str}).to_dict("records")
template=(root/"preview_template.html").read_text(encoding="utf-8")
(root/"dashboard_preview.html").write_text(template.replace("/* DATA */",json.dumps(data,ensure_ascii=False)),encoding="utf-8")
