"""Build the Oscar data for class 3: the films nominated at the 97th Academy Awards
(nominations announced 23 January 2025, ceremony 2 March 2025).

    data/oscars_2025_nominees.csv  one row per film: categories it was nominated in and won
    data/oscars_2025_daily.csv     daily page views by people (agent=user, all access) of each
                                   film's English Wikipedia article, 1 September 2024 - 31 May 2025

Nominations and wins come from Wikidata: statements "nominated for" (P1411) and
"award received" (P166) with the qualifier "statement is subject of" (P805) = 97th Academy
Awards. For nominations given to people (actors, directors, ...) or songs, the film is the
qualifier "for work" (P1686). Only films (by their Wikidata "instance of") with an English
Wikipedia article are kept. Only the Python standard library is needed:

    python scripts/fetch_oscars_2025.py
"""
import csv, json, os, time, urllib.parse, urllib.request
from collections import defaultdict
from pathlib import Path

CONTACT = os.environ.get("WIKIMEDIA_CONTACT") or (
    f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}" if "GITHUB_REPOSITORY" in os.environ else "")
UA = f"comsocsci-course-data/1.0 (teaching material; {CONTACT}) python-urllib"
DATA = Path(__file__).resolve().parent.parent / "data"
START, END = "20240901", "20250531"


def get_json(url, tries=8, data=None):
    err = ""
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = f"HTTP {e.code}: {e.read()[:300]!r}"
            if e.code == 429:
                time.sleep(float(e.headers.get("Retry-After") or 5))
                continue
        except Exception as e:
            err = repr(e)
        time.sleep(2 ** k)
    raise RuntimeError(f"failed: {url}\n{err}")


def ceremony_qid():
    d = get_json("https://www.wikidata.org/w/api.php?action=wbgetentities&sites=enwiki&titles=97th_Academy_Awards"
                 "&props=info&format=json")
    return next(iter(d["entities"]))


QUERY = """
SELECT ?subject ?work ?category ?won WHERE {
  { ?subject p:P1411 ?st . ?st ps:P1411 ?category ; pq:P805 wd:%(q)s . BIND(false AS ?won) }
  UNION
  { ?subject p:P166 ?st . ?st ps:P166 ?category ; pq:P805 wd:%(q)s . BIND(true AS ?won) }
  OPTIONAL { ?st pq:P1686 ?work . }
}
"""
# instance-of (P31) values that count as a film
FILM_CLASSES = {"Q11424", "Q24862", "Q93204", "Q202866", "Q24869", "Q506240", "Q17517379", "Q20667187",
                "Q112158242", "Q29168811", "Q226730", "Q1259759", "Q18011172"}


def entities(qids, props):
    out, qids = {}, sorted(set(qids))
    for i in range(0, len(qids), 50):
        d = get_json("https://www.wikidata.org/w/api.php?action=wbgetentities&format=json&languages=en"
                     f"&props={props}&ids=" + "|".join(qids[i:i + 50]))
        out.update((d or {}).get("entities", {}))
        time.sleep(0.2)
    return out


def nominees(q, film_titles):
    d = get_json("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(QUERY % {"q": q}))
    rows = []
    for b in d["results"]["bindings"]:
        subj = b["subject"]["value"].rsplit("/", 1)[1]
        work = b["work"]["value"].rsplit("/", 1)[1] if "work" in b else None
        rows.append((work or subj, b["category"]["value"].rsplit("/", 1)[1], b["won"]["value"] == "true"))
    ent = entities([r[0] for r in rows], "claims|sitelinks")
    cats = entities([r[1] for r in rows], "labels")
    films = defaultdict(lambda: {"nominated": set(), "won": set()})
    for qid, cat, won in rows:
        e = ent.get(qid, {})
        title = e.get("sitelinks", {}).get("enwiki", {}).get("title")
        p31 = {c["mainsnak"].get("datavalue", {}).get("value", {}).get("id") for c in e.get("claims", {}).get("P31", [])}
        if not title or not (p31 & FILM_CLASSES or title in film_titles):
            continue
        label = cats.get(cat, {}).get("labels", {}).get("en", {}).get("value", cat)
        films[title]["nominated"].add(label)          # a win is also a nomination
        if won:
            films[title]["won"].add(label)
    return films


def daily(title):
    t = urllib.parse.quote(title.replace(" ", "_"), safe="")
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
           f"en.wikipedia.org/all-access/user/{t}/daily/{START}00/{END}00")
    d = get_json(url)
    return [(f"{i['timestamp'][:4]}-{i['timestamp'][4:6]}-{i['timestamp'][6:8]}", i["views"]) for i in (d or {}).get("items", [])]


def main():
    q = ceremony_qid()
    fpath = DATA / "films_2024.csv"
    release = {r["title"]: r["release_date"] for r in csv.DictReader(open(fpath, encoding="utf-8"))} if fpath.exists() else {}
    films = nominees(q, set(release))
    print(f"97th Academy Awards = {q}: {len(films)} films, "
          f"{sum(len(f['nominated']) for f in films.values())} nominations, {sum(len(f['won']) for f in films.values())} wins")
    rows, days = [], []
    for t, f in sorted(films.items(), key=lambda kv: (-len(kv[1]["nominated"]), kv[0])):
        series = daily(t)
        days += [(t, d, v) for d, v in series]
        rows.append((t, release.get(t, ""), len(f["nominated"]), len(f["won"]),
                     "; ".join(sorted(f["nominated"])), "; ".join(sorted(f["won"]))))
        time.sleep(0.05)
    with open(DATA / "oscars_2025_nominees.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["title", "release_date", "n_nominations", "n_wins", "nominated_for", "won"])
        w.writerows(rows)
    with open(DATA / "oscars_2025_daily.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["title", "date", "views"])
        w.writerows(days)
    for r in rows:
        print(r[:4])


if __name__ == "__main__":
    main()
