from pathlib import Path
import sqlite3, re, json
root=Path(__file__).resolve().parent
db=sqlite3.connect(root/"results/analysis.sqlite")
sql=(root/"answers.sql").read_text()
pieces=re.split(r"(?m)^-- Q(\d+)\s*$",sql)
answers={}
for i in range(1,len(pieces),2):
    n=int(pieces[i])
    result=[]
    for statement in pieces[i+1].split(";"):
        if not statement.strip(): continue
        cur=db.execute(statement)
        result.extend([dict(zip([c[0] for c in cur.description],r)) for r in cur.fetchall()])
    answers[f"Q{n:02}"]=result
db.close()
(root/"results/answers.json").write_text(json.dumps(answers,indent=2))
print(json.dumps(answers,indent=2))
