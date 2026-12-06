"""Build data/films_2024_views_2025.csv for class 3.

English Wikipedia articles in Category:2024 films, and their total page views by
people (agent=user, all access) in calendar year 2025, from the Wikimedia page
views API. Only the Python standard library is needed:

    python scripts/fetch_films_data.py

It is run once by the GitHub Actions workflow "Fetch class 3 data".
"""
import csv, json, os, time, urllib.parse, urllib.request
from pathlib import Path

# Wikimedia asks API clients to identify themselves with a way to contact them, and
# rate-limits anonymous clients hard. In GitHub Actions this defaults to the repository URL.
CONTACT = os.environ.get("WIKIMEDIA_CONTACT") or (
    f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}" if "GITHUB_REPOSITORY" in os.environ else "")
UA = f"comsocsci-course-data/1.0 (teaching material; {CONTACT}) python-urllib"
CATEGORY = "Category:2024 films"
START, END = "2025010100", "2025123100"
OUT = Path(__file__).resolve().parent.parent / "data" / "films_2024_views_2025.csv"


def get_json(url, tries=8):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = f"HTTP {e.code}: {e.read()[:300]!r}"
            if e.code == 429:  # rate limited: wait as asked, then retry
                wait = float(e.headers.get("Retry-After") or 5)
                print(f"429, waiting {wait}s", flush=True)
                time.sleep(wait)
                continue
        except Exception as e:
            err = repr(e)
        time.sleep(2 ** k)
    raise RuntimeError(f"failed: {url}\n{err}")


def category_members(category):
    titles, params = [], {"action": "query", "list": "categorymembers", "cmtitle": category,
                          "cmnamespace": 0, "cmlimit": "max", "format": "json"}
    while True:
        d = get_json("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params))
        titles += [m["title"] for m in d["query"]["categorymembers"]]
        if "continue" not in d:
            return titles
        params.update(d["continue"])


def views_2025(title):
    t = urllib.parse.quote(title.replace(" ", "_"), safe="")
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
           f"en.wikipedia.org/all-access/user/{t}/monthly/{START}/{END}")
    d = get_json(url)
    return sum(i["views"] for i in d["items"]) if d else 0


def main():
    titles = category_members(CATEGORY)
    print(f"{len(titles)} articles in {CATEGORY}")
    views = []
    for i, t in enumerate(titles):   # one request at a time, to stay within the API rate limits
        views.append(views_2025(t))
        time.sleep(0.05)
        if i % 250 == 0:
            print(f"{i}/{len(titles)}", flush=True)
    rows = sorted(zip(titles, views), key=lambda r: -r[1])
    OUT.parent.mkdir(exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["title", "views_2025"])
        w.writerows(rows)
    print(f"wrote {OUT}: {len(rows)} films, {sum(v == 0 for _, v in rows)} with zero views")
    print("top 5:", rows[:5])


if __name__ == "__main__":
    main()
