import csv, json, os, sys
from datetime import date

src, tpl, out = "watchlist.csv", "template.html", "public/index.html"
films = []
with open(src, newline="", encoding="utf-8-sig") as f:
    for i, r in enumerate(csv.DictReader(f)):
        films.append({"d": r["Date"], "t": r["Name"], "y": int(r["Year"]), "u": r["Letterboxd URI"], "i": i})
data = json.dumps({"exported": date.today().isoformat(), "films": films}, ensure_ascii=False).replace("</", "<\\/")
html = open(tpl, encoding="utf-8").read().replace("__DATA__", data)
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w", encoding="utf-8").write(html)
print(len(films), "películas ->", out)
