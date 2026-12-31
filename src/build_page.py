"""Writes docs/data.js from the outputs and copies the pages."""
import json
import pandas as pd

r = pd.read_csv("outputs/retests.csv")
R = json.load(open("outputs/results.json"))
c = r[r.z1 > 1.96].copy()
c["at"] = [int(t[:8], 16) for t in c.test1]  # the archive's test ids start with a timestamp
rows = []
for a in c.sort_values("at").itertuples():
    b, s = a.B.strip(), a.S.strip()
    rows.append([a.test1, round(a.hours, 1), b, "" if b == s else s] + [int(getattr(a, k)) for k in ("cb1", "nb1", "cs1", "ns1", "cb2", "nb2", "cs2", "ns2")])
w = R["split_by_week"]
starts = pd.to_datetime([x["week"][:10] for x in w])
assert all((starts[1:] - starts[:-1]).days == 7)
weeks = " ".join(f"{x['n']}:{100 * x['fail']:.1f}" for x in w)
j = ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in rows)
open("docs/data.js", "w").write("const TESTS=[\n" + j + "\n];\nconst WEEKS='" + weeks + "';\n")
open("docs/index.html", "w").write(open("src/page.html").read())
open("docs/report.html", "w").write(open("src/report.html").read())
