"""EXPERIMENTAL. Intenta leer tu watchlist pública de Letterboxd y actualizar watchlist.csv.
Si Letterboxd bloquea la petición o la página cambia, no toca nada y el CSV manual sigue valiendo."""
import csv, html, re, sys, time, urllib.request
from datetime import date

USER = "aleof23"
CSV = "watchlist.csv"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
FIELDS = ["Date", "Name", "Year", "Letterboxd URI"]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def attr(tag, name):
    m = re.search(r'\b%s="([^"]*)"' % re.escape(name), tag)
    return html.unescape(m.group(1)) if m else None


def parse(page):
    films = []
    for tag in re.findall(r"<(?:div|li|a)[^>]*\bdata-(?:film|item)-link=\"[^\"]+\"[^>]*>", page):
        link = attr(tag, "data-film-link") or attr(tag, "data-item-link")
        name = attr(tag, "data-film-name") or attr(tag, "data-item-name") or ""
        year = attr(tag, "data-film-release-year")
        full = attr(tag, "data-item-full-display-name") or attr(tag, "data-item-name") or ""
        m = re.search(r"\((\d{4})\)\s*$", full or name)
        if not year and m:
            year = m.group(1)
        name = re.sub(r"\s*\(\d{4}\)\s*$", "", name)
        if link and name:
            films.append({"Name": name, "Year": year or "0", "link": link})
    return films


def key(name, year):
    return re.sub(r"[^a-z0-9]+", "", name.lower()) + str(year)


def main():
    existing = list(csv.DictReader(open(CSV, newline="", encoding="utf-8-sig")))
    by_key = {key(r["Name"], r["Year"]): r for r in existing}
    seen, scraped = set(), []
    for n in range(1, 80):
        url = "https://letterboxd.com/%s/watchlist/%s" % (USER, "" if n == 1 else "page/%d/" % n)
        films = parse(get(url))
        new = [f for f in films if f["link"] not in seen]
        if not new:
            break
        for f in new:
            seen.add(f["link"])
            scraped.append(f)
        time.sleep(1.5)
    if not scraped:
        raise RuntimeError("no se reconoció ninguna película en la página")
    if len(scraped) < 0.5 * len(existing):
        raise RuntimeError("solo %d películas frente a %d en el CSV; parece una lectura incompleta" % (len(scraped), len(existing)))

    keep_keys = {key(f["Name"], f["Year"]) for f in scraped}
    out, added = [], 0
    for r in existing:
        if key(r["Name"], r["Year"]) in keep_keys:
            out.append(r)
    for f in scraped:
        k = key(f["Name"], f["Year"])
        if k not in by_key:
            out.append({"Date": date.today().isoformat(), "Name": f["Name"], "Year": f["Year"],
                        "Letterboxd URI": "https://letterboxd.com" + f["link"]})
            added += 1
    removed = len(existing) - (len(out) - added)
    if added or removed:
        with open(CSV, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(out)
    print("Sincronizado: +%d nuevas, -%d quitadas, total %d" % (added, removed, len(out)))


if __name__ == "__main__":
    try:
        main()
    except Exception as ex:
        print("sync.py no pudo actualizar la lista (se mantiene el CSV actual):", ex)
    sys.exit(0)
