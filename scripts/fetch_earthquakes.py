"""Download NOAA NCEI significant earthquakes, 1900-2020, and save one row per earthquake.

Source: NOAA National Centers for Environmental Information (NCEI), Global Significant Earthquake Database,
doi:10.7289/V5TD9V7K. Uses the public HazEL API.
"""
import csv, time, requests

URL = "https://www.ngdc.noaa.gov/hazel/hazard-service/api/v1/earthquakes"
rows, page = [], 1
while True:
    r = requests.get(URL, params={"minYear": 1900, "maxYear": 2020, "page": page}, timeout=60)
    r.raise_for_status()
    j = r.json()
    for it in j["items"]:
        rows.append({k: it.get(k) for k in ["year", "month", "day", "country", "locationName", "eqMagnitude",
                                            "deaths", "totalDeaths"]})
    print("page", page, "of", j.get("totalPages"), len(rows))
    if page >= j.get("totalPages", 1):
        break
    page += 1
    time.sleep(0.5)
with open("data/earthquakes_1900_2020.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)
print(len(rows), "earthquakes")
