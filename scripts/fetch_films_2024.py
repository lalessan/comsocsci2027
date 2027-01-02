"""Build data/films_2024.csv for class 3.

English Wikipedia articles in Category:2024 films, their release date (the earliest
date in the "released" field of the article's infobox; if there is none, the earliest
non-deprecated "publication date", P577, on Wikidata, with at least month precision), and their
page views by people (agent=user, all access) from 30 days before the release date to 364 days
after it (395 days: the pre-release interest and the whole first year).
Only the Python standard library is needed:

    python scripts/fetch_films_2024.py

It is run by the GitHub Actions workflow "Fetch class 3 data".
"""
import csv, datetime as dt, json, os, time, urllib.parse, urllib.request
from pathlib import Path

CONTACT = os.environ.get("WIKIMEDIA_CONTACT") or (
    f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}" if "GITHUB_REPOSITORY" in os.environ else "")
UA = f"comsocsci-course-data/1.0 (teaching material; {CONTACT}) python-urllib"
CATEGORY = "Category:2024 films"
OUT = Path(__file__).resolve().parent.parent / "data" / "films_2024.csv"


def get_json(url, tries=8):
    err = ""
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = f"HTTP {e.code}: {e.read()[:300]!r}"
            if e.code == 429:
                wait = float(e.headers.get("Retry-After") or 5)
                print(f"429, waiting {wait}s", flush=True)
                time.sleep(wait)
                continue
        except Exception as e:
            err = repr(e)
        time.sleep(2 ** k)
    raise RuntimeError(f"failed: {url}\n{err}")


def category_members_with_qid(category):
    """title -> Wikidata id, for the articles in the category."""
    out, params = {}, {"action": "query", "generator": "categorymembers", "gcmtitle": category,
                       "gcmnamespace": 0, "gcmlimit": "max", "prop": "pageprops",
                       "ppprop": "wikibase_item", "format": "json"}
    while True:
        d = get_json("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params))
        for p in d.get("query", {}).get("pages", {}).values():
            out[p["title"]] = p.get("pageprops", {}).get("wikibase_item")
        if "continue" not in d:
            return out
        params.update(d["continue"])


def _dates_from_entities(d, out):
    for q, e in (d or {}).get("entities", {}).items():
        dates = []
        for c in e.get("claims", {}).get("P577", []):
            if c.get("rank") == "deprecated":   # e.g. planned dates that were later postponed
                continue
            v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
            if not v or v.get("precision", 0) < 10:
                continue
            y, m, day = v["time"][1:11].split("-")
            dates.append(dt.date(int(y), int(m), max(int(day), 1)))
        if dates:
            out[q] = min(dates)


def release_dates(qids):
    """Wikidata id -> earliest P577 date with month or day precision.
    A batch fails as a whole if one id is invalid, so failed batches are retried one id at a time."""
    out, qids = {}, [q for q in qids if q]
    base = "https://www.wikidata.org/w/api.php?action=wbgetentities&props=claims&format=json&ids="
    for i in range(0, len(qids), 50):
        batch = qids[i:i + 50]
        d = get_json(base + "|".join(batch))
        if not d or "entities" not in d:
            for q in batch:
                _dates_from_entities(get_json(base + q), out)
        else:
            _dates_from_entities(d, out)
        time.sleep(0.2)
    return out


MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}


def infobox_dates(titles):
    """Fallback: first date in the 'released' field of the Wikipedia infobox."""
    import re
    out = {}
    for i in range(0, len(titles), 50):
        params = {"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                  "titles": "|".join(titles[i:i + 50]), "format": "json", "formatversion": "2"}
        d = get_json("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params))
        for p in d.get("query", {}).get("pages", []):
            try:
                text = p["revisions"][0]["slots"]["main"]["content"]
            except (KeyError, IndexError):
                continue
            m = re.search(r"\|\s*released\s*=(.*?)(?=\n\s*\|\s*[a-z_ ]+=|\n\}\})", text, re.S | re.I)
            if not m:
                continue
            field, dates = m.group(1), []
            # {{Film date|df=y|2024|7|22|place|2024|7|26|US}}: every year|month|day triple counts
            for tpl in re.findall(r"\{\{\s*(?:film date|start date)(.*?)\}\}", field, re.S | re.I):
                parts = [x.strip() for x in tpl.split("|") if "=" not in x]
                for j in range(len(parts) - 1):
                    if re.fullmatch(r"\d{4}", parts[j]) and re.fullmatch(r"\d{1,2}", parts[j + 1]):
                        day = parts[j + 2] if j + 2 < len(parts) and re.fullmatch(r"\d{1,2}", parts[j + 2]) else "1"
                        try:
                            dates.append(dt.date(int(parts[j]), int(parts[j + 1]), int(day)))
                        except ValueError:
                            pass
            for da, mo, y in re.findall(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", field):
                if mo.lower() in MONTHS: dates.append(dt.date(int(y), MONTHS[mo.lower()], int(da)))
            for mo, da, y in re.findall(r"([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})", field):
                if mo.lower() in MONTHS: dates.append(dt.date(int(y), MONTHS[mo.lower()], int(da)))
            if dates:
                out[p["title"]] = min(dates)
        time.sleep(0.2)
    return out


def views_window(title, release):
    start, end = release - dt.timedelta(days=30), release + dt.timedelta(days=364)
    t = urllib.parse.quote(title.replace(" ", "_"), safe="")
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
           f"en.wikipedia.org/all-access/user/{t}/daily/{start:%Y%m%d}00/{end:%Y%m%d}00")
    d = get_json(url)
    items = [i for i in (d or {}).get("items", []) if i["views"] > 0]
    first = f"{items[0]['timestamp'][:4]}-{items[0]['timestamp'][4:6]}-{items[0]['timestamp'][6:8]}" if items else ""
    return sum(i["views"] for i in items), first   # first: first day with views (about when the article appeared)


def main():
    qid = category_members_with_qid(CATEGORY)
    print(f"{len(qid)} articles in {CATEGORY}")
    # The infobox is what readers see, so it comes first; Wikidata (non-deprecated dates) is the fallback.
    date = infobox_dates(list(qid))
    print(f"{len(date)} dates from the infobox", flush=True)
    rel = release_dates([q for t, q in qid.items() if t not in date])
    fb = {t: rel[q] for t, q in qid.items() if t not in date and q in rel}
    date.update(fb)
    print(f"{len(fb)} more dates from Wikidata", flush=True)
    end_ok = dt.date.today() - dt.timedelta(days=366)
    rows = []
    for i, (t, q) in enumerate(qid.items()):
        d = date.get(t)
        if d is not None and d > end_ok:   # first year not complete yet
            d = None
        if d is None:
            continue
        rows.append((t, d.isoformat(), *views_window(t, d)))
        time.sleep(0.05)
        if i % 250 == 0:
            print(f"{i}/{len(qid)}", flush=True)
    rows.sort(key=lambda r: -r[2])
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["title", "release_date", "views", "first_day_with_views"])
        w.writerows(rows)
    print(f"wrote {OUT}: {len(rows)} films with a release date (of {len(qid)}), "
          f"{sum(r[2] == 0 for r in rows)} with zero views")
    print("top 5:", rows[:5])


if __name__ == "__main__":
    main()
