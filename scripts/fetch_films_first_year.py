"""Build data/films_2024_first_year.csv for class 3.

English Wikipedia articles in Category:2024 films, their release date (earliest
"publication date", P577, on Wikidata, with at least month precision), and their
page views by people (agent=user, all access) in the 365 days from the release date.
Only the Python standard library is needed:

    python scripts/fetch_films_first_year.py

It is run by the GitHub Actions workflow "Fetch class 3 data".
"""
import csv, datetime as dt, json, os, time, urllib.parse, urllib.request
from pathlib import Path

CONTACT = os.environ.get("WIKIMEDIA_CONTACT") or (
    f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}" if "GITHUB_REPOSITORY" in os.environ else "")
UA = f"comsocsci-course-data/1.0 (teaching material; {CONTACT}) python-urllib"
CATEGORY = "Category:2024 films"
OUT = Path(__file__).resolve().parent.parent / "data" / "films_2024_first_year.csv"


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


def release_dates(qids):
    """Wikidata id -> earliest P577 date with month or day precision."""
    out, qids = {}, [q for q in qids if q]
    for i in range(0, len(qids), 50):
        url = ("https://www.wikidata.org/w/api.php?action=wbgetentities&props=claims&format=json&ids="
               + "|".join(qids[i:i + 50]))
        d = get_json(url)
        for q, e in d.get("entities", {}).items():
            dates = []
            for c in e.get("claims", {}).get("P577", []):
                v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
                if not v or v.get("precision", 0) < 10:
                    continue
                y, m, day = v["time"][1:11].split("-")
                dates.append(dt.date(int(y), int(m), max(int(day), 1)))
            if dates:
                out[q] = min(dates)
        time.sleep(0.2)
    return out


def views_first_year(title, start):
    end = start + dt.timedelta(days=364)
    t = urllib.parse.quote(title.replace(" ", "_"), safe="")
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
           f"en.wikipedia.org/all-access/user/{t}/daily/{start:%Y%m%d}00/{end:%Y%m%d}00")
    d = get_json(url)
    return sum(i["views"] for i in d["items"]) if d else 0


def main():
    qid = category_members_with_qid(CATEGORY)
    print(f"{len(qid)} articles in {CATEGORY}")
    rel = release_dates(list(qid.values()))
    rows = []
    for i, (t, q) in enumerate(qid.items()):
        d = rel.get(q)
        if d is None:
            continue
        rows.append((t, d.isoformat(), views_first_year(t, d)))
        time.sleep(0.05)
        if i % 250 == 0:
            print(f"{i}/{len(qid)}", flush=True)
    rows.sort(key=lambda r: -r[2])
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["title", "release_date", "views_first_year"])
        w.writerows(rows)
    print(f"wrote {OUT}: {len(rows)} films with a release date (of {len(qid)}), "
          f"{sum(r[2] == 0 for r in rows)} with zero views")
    print("top 5:", rows[:5])


if __name__ == "__main__":
    main()
