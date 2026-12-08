"""Gemensamt för hämtning från Norges vägdatabas (NVDB, Statens vegvesen).

Öppet API utan nyckel. Data: © Statens vegvesen, licens NLOD.
Dokumentation: https://nvdb-docs.atlas.vegvesen.no
"""
import gzip
import json
import time
import urllib.error
import urllib.request

BASE = "https://nvdbapiles.atlas.vegvesen.no/vegobjekter/api/v4/vegobjekter"
PAGE = 800   # mer än så ger API:et inte per svar


def objects(type_id: int, include: str = "egenskaper,geometri,lokasjon", limit: int = 0):
    """Alla objekt av en typ, sida för sida. Koordinater i WGS84 (lat lon)."""
    url = f"{BASE}/{type_id}?inkluder={include}&srid=4326&antall={PAGE}"
    count = 0
    while url:
        data = _get(url)
        rows = data.get("objekter", [])
        if not rows:
            return
        for row in rows:
            yield row
            count += 1
            if limit and count >= limit:
                return
        url = ((data.get("metadata") or {}).get("neste") or {}).get("href")
        # Länken i svaret saknar ibland delen /api/v4.
        if url and "/api/v4/" not in url:
            url = url.replace("/vegobjekter/", "/vegobjekter/api/v4/vegobjekter/", 1)


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={
        "X-Client": "fartkamera-data", "User-Agent": "fartkamera-data",
        "Accept": "application/json", "Accept-Encoding": "gzip"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                return json.loads(raw)
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as error:
            if isinstance(error, urllib.error.HTTPError) and error.code in (400, 401, 403, 404):
                raise
            print(f"  försök {attempt + 1} misslyckades: {error}", flush=True)
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("Statens vegvesen svarar inte")


def prop(row: dict, prop_id: int):
    for p in row.get("egenskaper", []):
        if p.get("id") == prop_id:
            return p.get("verdi")
    return None
