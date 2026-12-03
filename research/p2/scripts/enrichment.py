"""P2 enrichment probes: Wikidata player attributes and Open-Meteo historical weather on small samples.

Usage: python research/p2/scripts/enrichment.py > research/p2/outputs/enrichment.txt
Network calls are few and small (one SPARQL query, a handful of weather requests).
"""
import json
from pathlib import Path

import pandas as pd
import requests

DATA = Path(__file__).resolve().parents[1] / "data"
UA = {"User-Agent": "cricket-companion-research/0.1 (exploratory feasibility audit)"}
SAMPLE = ["JJ Bumrah", "V Kohli", "RA Jadeja", "HH Pandya", "SA Yadav", "KA Pollard", "Rashid Khan",
          "TA Boult", "JC Buttler", "Shubman Gill", "MA Starc", "PJ Cummins", "Abhishek Sharma", "Arshdeep Singh",
          "Babar Azam", "Q de Kock", "N Pooran", "SP Narine", "Kuldeep Yadav", "YS Chahal"]


def wikidata(people: pd.DataFrame) -> None:
    rows = people[people.name.isin(SAMPLE)][["name", "key_cricinfo"]].dropna()
    ids = " ".join(f'"{c}"' for c in rows.key_cricinfo)
    # P2697 = ESPNcricinfo player ID; P741 = playing hand; P2545? not assumed - list all props found.
    q = f"""SELECT ?cid ?item ?itemLabel ?prop ?valLabel WHERE {{
      VALUES ?cid {{ {ids} }} ?item wdt:P2697 ?cid .
      OPTIONAL {{ ?item ?p ?val . ?prop wikibase:directClaim ?p .
                 FILTER(?prop IN (wd:P741, wd:P2545, wd:P413, wd:P106, wd:P569)) }}
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }}"""
    r = requests.get("https://query.wikidata.org/sparql", params={"query": q, "format": "json"}, headers=UA, timeout=60)
    print("wikidata status", r.status_code)
    if r.status_code != 200:
        print(r.text[:300])
        return
    res = r.json()["results"]["bindings"]
    found = {}
    for b in res:
        cid = b["cid"]["value"]
        f = found.setdefault(cid, {"item": b["item"]["value"].rsplit("/", 1)[1], "label": b["itemLabel"]["value"]})
        if "prop" in b:
            f.setdefault(b["prop"]["value"].rsplit("/", 1)[1], set()).add(b.get("valLabel", {}).get("value"))
    print(f"sample players with cricinfo id: {len(rows)}; matched in Wikidata via P2697: {len(found)}")
    for n, c in rows.itertuples(index=False):
        f = found.get(c)
        if not f:
            print(f"  {n}: NOT FOUND")
            continue
        print(f"  {n}: {f['item']} hand(P741)={f.get('P741')} bowling_style(P2545)={f.get('P2545')} "
              f"position(P413)={f.get('P413')}")


def weather() -> None:
    # Venue coordinates are NOT in Cricsheet; these are manually supplied public coordinates for the probe only.
    probes = [("Wankhede Stadium, Mumbai", 18.9389, 72.8258, "2025-04-17"),
              ("M Chinnaswamy Stadium, Bengaluru", 12.9788, 77.5996, "2025-05-03"),
              ("Melbourne Cricket Ground", -37.8200, 144.9834, "2025-02-01")]
    for name, lat, lon, day in probes:
        p = {"latitude": lat, "longitude": lon, "start_date": day, "end_date": day, "timezone": "auto",
             "hourly": "temperature_2m,relative_humidity_2m,dew_point_2m,precipitation,cloud_cover,wind_speed_10m"}
        r = requests.get("https://archive-api.open-meteo.com/v1/archive", params=p, headers=UA, timeout=60)
        print(f"open-meteo {name} {day}: status {r.status_code}")
        if r.status_code == 200:
            j = r.json()
            h = j["hourly"]
            i = h["time"].index(f"{day}T19:00") if f"{day}T19:00" in h["time"] else 0
            print("   grid elev", j.get("elevation"), "tz", j.get("timezone"), "fields", list(h)[1:])
            print("   at", h["time"][i], {k: h[k][i] for k in list(h)[1:]})
        else:
            print("  ", r.text[:200])


def registry_venues() -> None:
    f = next((DATA / "ext" / "ipl").glob("*.json"))
    reg = json.loads(f.read_text(encoding="utf-8"))["info"]["registry"]
    print("match registry sections:", list(reg))


if __name__ == "__main__":
    people = pd.read_csv(DATA / "raw" / "people.csv", dtype=str)
    registry_venues()
    wikidata(people)
    weather()
