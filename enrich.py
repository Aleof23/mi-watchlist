"""Enriquece la watchlist con datos de Letterboxd (nota) y TMDB (póster, géneros,
duración, sinopsis, director, dónde verla en España). Guarda todo en enriched.json.
Nunca falla el despliegue: si algo no va, la web sale con lo que haya."""
import csv, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime

KEY = os.environ.get("TMDB_API_KEY", "").strip()
CACHE = "enriched.json"
CSV = "watchlist.csv"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
REFRESH_DAYS = 30
MAX_REFRESH = 80      # refrescos de datos antiguos por ejecución
LB_DELAY = 1.2        # segundos entre peticiones a Letterboxd
TODAY = date.today()


def age(s):
    try:
        return (TODAY - datetime.strptime(s, "%Y-%m-%d").date()).days
    except Exception:
        return 10 ** 6


def http(url, headers=None, timeout=30):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace"), r.geturl()


def tmdb(path, **params):
    headers = {"accept": "application/json"}
    if len(KEY) > 40:
        headers["Authorization"] = "Bearer " + KEY
    else:
        params["api_key"] = KEY
    url = "https://api.themoviedb.org/3" + path + "?" + urllib.parse.urlencode(params)
    for attempt in range(3):
        try:
            body, _ = http(url, headers)
            return json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(2 + attempt * 2)
                continue
            if e.code == 404:
                return None
            raise
    return None


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def year_of(s):
    m = re.match(r"(\d{4})", s or "")
    return int(m.group(1)) if m else None


def search(title, year):
    for kind in ("movie", "tv"):
        res = tmdb("/search/" + kind, query=title, language="es-ES", include_adult="false")
        best, best_score = None, -1
        for c in (res or {}).get("results", [])[:10]:
            cy = year_of(c.get("release_date") if kind == "movie" else c.get("first_air_date"))
            if cy is None or abs(cy - year) > 1:
                continue
            names = {norm(c.get("title") or c.get("name")), norm(c.get("original_title") or c.get("original_name"))}
            score = (2 if norm(title) in names else 0) + (1 if cy == year else 0) + min(c.get("popularity", 0), 100) / 1000
            if score > best_score:
                best, best_score = c["id"], score
        if best:
            return best, kind
    return None, None


def providers(d):
    wp = ((d.get("watch/providers") or {}).get("results") or {}).get("ES") or {}
    pick = lambda k: [p["provider_name"] for p in wp.get(k, [])][:8]
    return {"pf": pick("flatrate"), "pr": pick("rent"), "pb": pick("buy"), "pl": wp.get("link")}


def details(tid, kind):
    d = tmdb("/%s/%d" % (kind, tid), language="es-ES", append_to_response="credits,watch/providers,videos",
             include_video_language="es,en")
    if not d:
        return None
    out = {"tid": tid, "tt": kind, "tmdb_at": TODAY.isoformat()}
    out["te"] = d.get("title") or d.get("name")
    out["to"] = d.get("original_title") or d.get("original_name")
    out["o"] = d.get("overview") or ""
    out["p"] = d.get("poster_path")
    out["g"] = [g["name"] for g in d.get("genres", [])]
    if kind == "movie":
        out["r"] = d.get("runtime") or None
        out["c"] = [c["iso_3166_1"] for c in d.get("production_countries", [])]
        out["dr"] = [c["name"] for c in (d.get("credits") or {}).get("crew", []) if c.get("job") == "Director"][:2]
    else:
        ert = d.get("episode_run_time") or []
        out["r"] = ert[0] if ert else None
        out["c"] = d.get("origin_country") or []
        out["dr"] = [c["name"] for c in d.get("created_by", [])][:2]
    out["ca"] = [c["name"] for c in (d.get("credits") or {}).get("cast", [])][:5]
    out["l"] = d.get("original_language")
    out["tm"] = round(d.get("vote_average") or 0, 1) or None
    out["tmn"] = d.get("vote_count") or 0
    vids = [v for v in (d.get("videos") or {}).get("results", []) if v.get("site") == "YouTube" and v.get("type") == "Trailer"]
    vids.sort(key=lambda v: (v.get("iso_639_1") != "es", not v.get("official")))
    out["tr"] = vids[0]["key"] if vids else None
    out.update(providers(d))
    return out


def lb_page(uri):
    html, final = http(uri, {"User-Agent": UA, "Accept-Language": "en"})
    if "Just a moment" in html[:3000] or "cf-chl" in html[:5000]:
        raise urllib.error.HTTPError(uri, 403, "challenge", None, None)
    out = {"lb_at": TODAY.isoformat(), "lbu": final}
    m = re.search(r'name="twitter:data2" content="([\d.]+) out of 5"', html) or re.search(r'"ratingValue":\s*([\d.]+)', html)
    out["lb"] = round(float(m.group(1)), 2) if m else None
    m = re.search(r'"ratingCount":\s*(\d+)', html)
    out["lbn"] = int(m.group(1)) if m else None
    m = re.search(r'data-tmdb-id="(\d+)"', html)
    t = re.search(r'data-tmdb-type="(movie|tv)"', html)
    if m:
        out["_tid"] = int(m.group(1))
        out["_tt"] = t.group(1) if t else "movie"
    return out


def main():
    rows = list(csv.DictReader(open(CSV, newline="", encoding="utf-8-sig")))
    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    live = {r["Letterboxd URI"] for r in rows}
    cache = {k: v for k, v in cache.items() if k in live}
    if not KEY:
        print("Aviso: no hay TMDB_API_KEY; solo se intentarán las notas de Letterboxd.")

    lb_fail, lb_on, refreshed, stats = 0, True, 0, {"lb": 0, "tmdb": 0, "nf": 0}
    for n, r in enumerate(rows, 1):
        uri, title, year = r["Letterboxd URI"], r["Name"], int(r["Year"])
        e = cache.setdefault(uri, {})
        old_lb = "lb_at" in e and age(e["lb_at"]) > REFRESH_DAYS
        old_tm = "tmdb_at" in e and age(e["tmdb_at"]) > REFRESH_DAYS
        need_lb = lb_on and ("lb_at" not in e or (old_lb and refreshed < MAX_REFRESH))
        need_tm = bool(KEY) and (("tmdb_at" not in e and not ("nf" in e and age(e["nf"]) < 14)) or (old_tm and refreshed < MAX_REFRESH))
        if old_lb or old_tm:
            refreshed += 1
        found_id = None
        if need_lb:
            try:
                got = lb_page(uri)
                lb_fail = 0
                found_id = (got.pop("_tid", None), got.pop("_tt", None))
                e.update(got)
                stats["lb"] += 1
            except Exception as ex:
                lb_fail += 1
                print("  Letterboxd no responde para %s (%s)" % (title, ex))
                if lb_fail >= 3:
                    lb_on = False
                    print("  Letterboxd bloquea las peticiones; se omiten las notas en esta ejecución.")
            time.sleep(LB_DELAY)
        if need_tm:
            try:
                tid, kind = (found_id or (None, None))
                if not tid:
                    tid, kind = e.get("tid"), e.get("tt")
                if not tid:
                    tid, kind = search(title, year)
                got = details(tid, kind) if tid else None
                if got:
                    e.update(got)
                    e.pop("nf", None)
                    stats["tmdb"] += 1
                else:
                    e["nf"] = TODAY.isoformat()
                    stats["nf"] += 1
                    print("  Sin coincidencia en TMDB: %s (%d)" % (title, year))
            except Exception as ex:
                print("  Error TMDB en %s: %s" % (title, ex))
        if n % 25 == 0:
            json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("Hecho. Letterboxd: %(lb)d · TMDB: %(tmdb)d · sin coincidencia: %(nf)d" % stats)


if __name__ == "__main__":
    try:
        main()
    except Exception as ex:
        print("enrich.py terminó con error, se sigue sin datos nuevos:", ex)
    sys.exit(0)
