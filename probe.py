#!/usr/bin/env python3
"""Tillfällig provkörning: hur ser Hastighetsgräns ut i Trafikverkets API?"""
import json, os, sys, time, urllib.request, urllib.error
from xml.sax.saxutils import quoteattr

KEY = os.environ["TRAFIKVERKET_KEY"].strip()
URL = "https://api.trafikinfo.trafikverket.se/v2/data.json"

def ask(query, label):
    body = f"<REQUEST><LOGIN authenticationkey={quoteattr(KEY)} />{query}</REQUEST>"
    req = urllib.request.Request(URL, data=body.encode(), headers={"Content-Type": "text/xml"}, method="POST")
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        print(f"## {label}: HTTP {e.code}: {e.read()[:600].decode(errors='replace')}")
        return None
    print(f"## {label}: {len(raw)} byte på {time.time()-t:.1f} s")
    return json.loads(raw)

Q = 'objecttype="Hastighetsgräns" namespace="Vägdata.NVDB_DK_O" schemaversion="1.4"'

d = ask(f'<QUERY {Q} limit="3"></QUERY>', "3 rader, alla fält")
if d: print(json.dumps(d, ensure_ascii=False, indent=1)[:6000])

inc = "<INCLUDE>GID</INCLUDE><INCLUDE>Högsta_tillåtna_hastighet</INCLUDE><INCLUDE>Direction</INCLUDE><INCLUDE>Geometry.WKT-WGS84-3D</INCLUDE>"
for lim in (10000, 50000):
    d = ask(f'<QUERY {Q} limit="{lim}" orderby="GID"><FILTER><EQ name="Deleted" value="false"/></FILTER>{inc}</QUERY>', f"{lim} rader sorterade på GID")
    if d:
        res = d["RESPONSE"]["RESULT"][0]
        rows = res.get("Hastighetsgräns", [])
        print("rader:", len(rows), "info:", json.dumps(res.get("INFO"), ensure_ascii=False), "fel:", res.get("ERROR"))
        if rows: print("första:", json.dumps(rows[0], ensure_ascii=False)[:500], "\nsista GID:", rows[-1].get("GID"))

# Hur många rader finns? Hoppa långt fram med skip.
for skip in (500000, 1000000, 2000000, 4000000):
    d = ask(f'<QUERY {Q} limit="1" skip="{skip}" orderby="GID"><INCLUDE>GID</INCLUDE></QUERY>', f"skip {skip}")
    if d:
        res = d["RESPONSE"]["RESULT"][0]
        print("rader:", len(res.get("Hastighetsgräns", [])), res.get("ERROR"))
