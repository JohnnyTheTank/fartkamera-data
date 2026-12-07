#!/usr/bin/env python3
"""Hämtar skolor, förskolor och sjukhus i Sverige från OpenStreetMap och
skriver places.json i den mapp som anges.

Användning: fetch_places.py <mapp> [fil]

Utan fil frågas Overpass-servrarna direkt. Det fungerar från en vanlig dator
men sällan från GitHub, som servrarna ofta stänger ute. Det nattliga jobbet
laddar därför ner hela Sverigekartan från Geofabrik, plockar ut platserna med
verktyget osmium och skickar in resultatet som fil (.geojsonseq). En fil som
slutar på .json läses som ett sparat svar från Overpass.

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


def read_geojsonseq(path: Path) -> dict:
    """Gör om osmiums export (en GeoJSON-rad per plats) till samma form som
    Overpass svarar med. Platsen blir mitten av byggnadens eller områdets yta."""
    def points(coords):
        if coords and isinstance(coords[0], (int, float)):
            yield coords
        else:
            for part in coords:
                yield from points(part)

    elements = []
    with path.open(encoding="utf-8") as lines:
        for line in lines:
            line = line.strip("\x1e\n ")
            if not line:
                continue
            feature = json.loads(line)
            pts = list(points((feature.get("geometry") or {}).get("coordinates") or []))
            if not pts:
                continue
            lons = [p[0] for p in pts]
            lats = [p[1] for p in pts]
            elements.append({"lat": (min(lats) + max(lats)) / 2,
                             "lon": (min(lons) + max(lons)) / 2,
                             "tags": feature.get("properties") or {}})
    return {"elements": elements}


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
    # osmium ger vissa byggnader två gånger (som linje och som yta).
    places = [list(p) for p in {tuple(p) for p in places}]
    places.sort(key=lambda p: (p[1], p[2], p[0], p[3]))
    return places


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 1
    out = Path(sys.argv[1]) / "places.json"
    if len(sys.argv) > 2:
        source = Path(sys.argv[2])
        if source.suffix == ".geojsonseq":
            data = read_geojsonseq(source)
        else:
            data = json.loads(source.read_text(encoding="utf-8"))
    else:
        data = download()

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
