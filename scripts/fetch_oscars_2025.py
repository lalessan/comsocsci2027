"""Build the Oscar data for class 3: the films nominated at the 97th Academy Awards
(nominations announced 23 January 2025, ceremony 2 March 2025).

    data/oscars_2025_nominees.csv  one row per film: categories it was nominated in and won
    data/oscars_2025_daily.csv     daily page views by people (agent=user, all access) of each
                                   film's English Wikipedia article, 1 September 2024 - 31 May 2025

Nominations and wins come from the "Awards" table of the English Wikipedia article
"97th Academy Awards" (the winner is listed first in each category). For nominations given
to people (actors, directors, ...) or songs, the film is the one named in the line. Only the Python standard library is needed:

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


ARTICLE = "97th Academy Awards"


def wikitext(title):
    params = {"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
              "titles": title, "format": "json", "formatversion": "2", "redirects": "1"}
    d = get_json("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params))
    return d["query"]["pages"][0]["revisions"][0]["slots"]["main"]["content"]


def canonical(titles):
    """Follow redirects, so that link targets match article titles."""
    out, titles = {}, sorted(set(titles))
    for i in range(0, len(titles), 50):
        params = {"action": "query", "titles": "|".join(titles[i:i + 50]), "redirects": "1",
                  "format": "json", "formatversion": "2"}
        d = get_json("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params))
        q = d.get("query", {})
        m = {n["from"]: n["to"] for n in q.get("normalized", [])}
        r = {n["from"]: n["to"] for n in q.get("redirects", [])}
        for t in titles[i:i + 50]:
            x = m.get(t, t)
            out[t] = r.get(x, x)
    return out


def nominees():
    """Parse the 'Awards' table of the Wikipedia article: in each category the winner is the
    first bullet ('* '), the other nominees are sub-bullets ('** '). The film is the first
    italic link in the line (for acting and song nominations, the film named after the person or song)."""
    import re
    text = wikitext(ARTICLE)
    start = text.index("{{Award category")
    end = text.index("\n|}", text.rindex("{{Award category"))
    rows, category = [], None
    for line in text[start:end].split("\n"):
        m = re.search(r"\{\{Award category\|[^|]*\|\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", line)
        if m:
            category = m.group(1).strip()
            continue
        m = re.match(r"\s*(\*+)\s*(.*)", line)
        if not m or category is None:
            continue
        won = m.group(1) == "*"
        # italics are two apostrophes, bold italic five; bold alone (three) marks people and is skipped
        film = re.search(r"(?<!')(?:''|''''')\[\[([^\]|]+)(?:\|[^\]]*)?\]\]", m.group(2))
        if film:
            rows.append((film.group(1).strip(), category, won))
    canon = canonical([r[0] for r in rows])
    films = defaultdict(lambda: {"nominated": set(), "won": set()})
    for t, cat, won in rows:
        films[canon[t]]["nominated"].add(cat)
        if won:
            films[canon[t]]["won"].add(cat)
    return films


def daily(title):
    t = urllib.parse.quote(title.replace(" ", "_"), safe="")
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
           f"en.wikipedia.org/all-access/user/{t}/daily/{START}00/{END}00")
    d = get_json(url)
    return [(f"{i['timestamp'][:4]}-{i['timestamp'][4:6]}-{i['timestamp'][6:8]}", i["views"]) for i in (d or {}).get("items", [])]


def main():
    fpath = DATA / "films_2024.csv"
    release = {r["title"]: r["release_date"] for r in csv.DictReader(open(fpath, encoding="utf-8"))} if fpath.exists() else {}
    films = nominees()
    print(f"{ARTICLE}: {len(films)} films, "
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
