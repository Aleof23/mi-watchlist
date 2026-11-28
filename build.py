import csv, json, os
from datetime import date

films = []
with open("watchlist.csv", newline="", encoding="utf-8-sig") as f:
    for i, r in enumerate(csv.DictReader(f)):
        films.append({"d": r["Date"], "t": r["Name"], "y": int(r["Year"]), "u": r["Letterboxd URI"], "i": i})

cache = json.load(open("enriched.json", encoding="utf-8")) if os.path.exists("enriched.json") else {}
KEYS = ["te", "to", "o", "p", "g", "r", "c", "dr", "ca", "l", "tm", "tmn", "tr", "tt", "pf", "pr", "pb", "pl", "lb", "lbn", "lbu"]
enriched = 0
for f in films:
    e = cache.get(f["u"], {})
    got = {k: e[k] for k in KEYS if e.get(k) not in (None, "", [])}
    if got:
        enriched += 1
    f.update(got)

data = json.dumps({"exported": date.today().isoformat(), "films": films, "enriched": enriched}, ensure_ascii=False).replace("</", "<\\/")
html = open("template.html", encoding="utf-8").read().replace("__DATA__", data)
os.makedirs("public", exist_ok=True)
open("public/index.html", "w", encoding="utf-8").write(html)
print(len(films), "películas,", enriched, "con datos extra ->", "public/index.html")
