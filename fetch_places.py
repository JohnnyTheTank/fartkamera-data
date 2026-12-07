#!/usr/bin/env python3
"""Hämtar skolor, förskolor och sjukhus i Sverige från OpenStreetMap och
skriver places.json i den mapp som anges.

Användning: fetch_places.py <mapp> [sparad-overpass-fil.json]

Filen innehåller en rad per plats: [typ, latitud, longitud, namn]
där typ är "s" (skola), "k" (förskola) eller "h" (sjukhus).

Data: © OpenStreetMap-bidragsgivare, licens ODbL.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# Flera servrar, eftersom de gratis Overpass-servrarna ibland är upptagna.
SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
QUERY = (
    '[out:json][timeout:300];'
    'area["ISO3166-1"="SE"][admin_level=2]->.se;'
    '(nwr["amenity"~"^(school|kindergarten|hospital)$"](area.se););'
    'out center tags;'
)
TYPES = {"school": "s", "kindergarten": "k", "hospital": "h"}
# Sverige har över 10 000 sådana platser i kartan. Färre än så här betyder
# att något gått fel, och då skrivs ingenting (den gamla filen ligger kvar).
MIN_PLACES = 5000


def download() -> dict:
    body = urllib.parse.urlencode({"data": QUERY}).encode()
    last = None
    for attempt in range(2):
        for server in SERVERS:
            try:
                req = urllib.request.Request(server, data=body,
                                             headers={"User-Agent": "fartkamera-data"})
                with urllib.request.urlopen(req, timeout=400) as resp:
                    data = json.load(resp)
                if len(data.get("elements", [])) >= MIN_PLACES:
                    return data
                last = f"{server}: bara {len(data.get('elements', []))} platser"
            except Exception as error:  # nätfel, upptagen server, trasigt svar
                last = f"{server}: {error}"
            print(last, file=sys.stderr)
        time.sleep(60)
    raise RuntimeError(f"Ingen Overpass-server svarade ({last})")


def convert(data: dict) -> list[list]:
    places = []
    for element in data["elements"]:
        kind = TYPES.get(element.get("tags", {}).get("amenity"))
        point = element if "lat" in element else element.get("center")
        if not kind or not point:
            continue
        name = (element["tags"].get("name") or "").strip()[:60]
        places.append([kind, round(point["lat"], 5), round(point["lon"], 5), name])
    # Samma ordning varje gång, så att filen bara ändras när innehållet gör det.
    places.sort(key=lambda p: (p[1], p[2], p[0], p[3]))
    return places


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 1
    out = Path(sys.argv[1]) / "places.json"
    data = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")) if len(sys.argv) > 2 else download()

    places = convert(data)
    if len(places) < MIN_PLACES:
        print(f"Bara {len(places)} platser, skriver inte", file=sys.stderr)
        return 1

    if out.exists():
        try:
            if json.loads(out.read_text(encoding="utf-8")).get("places") == places:
                print(f"Oförändrat ({len(places)} platser)")
                return 0
        except ValueError:
            pass

    counts = {k: sum(1 for p in places if p[0] == k) for k in "skh"}
    doc = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "© OpenStreetMap-bidragsgivare (ODbL)",
        "count": len(places),
        "places": places,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Skrev {len(places)} platser: {counts['s']} skolor, {counts['k']} förskolor, {counts['h']} sjukhus")
    return 0


if __name__ == "__main__":
    sys.exit(main())
