"""Download the lead image of the English Wikipedia article on Vilfredo Pareto, with its Commons licence."""
import json, os, requests
H = {"User-Agent": f"course-site-bot/1.0 (https://github.com/{os.environ.get('GITHUB_REPOSITORY', 'course')})"}
s = requests.get("https://en.wikipedia.org/api/rest_v1/page/summary/Vilfredo_Pareto", headers=H, timeout=30).json()
url = s["originalimage"]["source"]
fname = "File:" + requests.utils.unquote(url.split("/")[-1])
meta = requests.get("https://commons.wikimedia.org/w/api.php", headers=H, timeout=30, params={
    "action": "query", "titles": fname, "prop": "imageinfo", "iiprop": "extmetadata|url", "format": "json"}).json()
os.makedirs("data/images", exist_ok=True)
ext = url.rsplit(".", 1)[-1].lower()
open(f"data/images/pareto.{ext}", "wb").write(requests.get(url, headers=H, timeout=60).content)
info = list(meta["query"]["pages"].values())[0].get("imageinfo", [{}])[0]
em = info.get("extmetadata", {})
json.dump({"file": fname, "page": info.get("descriptionurl"), "url": url,
           **{k: em.get(k, {}).get("value") for k in ["Artist", "LicenseShortName", "Credit", "DateTimeOriginal", "ImageDescription"]}},
          open("data/images/pareto.json", "w"), indent=1)
print(open("data/images/pareto.json").read())
