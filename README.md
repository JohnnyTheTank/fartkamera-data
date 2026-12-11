# fartkamera-data

[![On GitHub's Eye View](https://img.shields.io/badge/on-GitHub's_Eye_View-39d0ff)](https://johnnythetank.github.io/githubs-eye-view/#layers=nordic-speed-cameras)

Färdiga datafiler för appen Fartkamera. Allt tas fram av GitHub Actions
(`.github/workflows/update.yml`) och läggs ut via GitHub Pages från grenen `gh-pages`.

| Fil | Innehåll | Källa | Uppdateras |
| --- | --- | --- | --- |
| `cameras.json` | Sveriges fartkameror | Trafikverkets öppna API (TrafficSafetyCamera) | Varje natt |
| `speed/<ruta>.bin` | Hastighetsgränser som kartrutor | Trafikverket, NVDB (Hastighetsgräns) | Söndagar |
| `places.json` | Skolor, förskolor och sjukhus | OpenStreetMap | Söndagar |
| `cameras_no.json` | Norges fartkameror | Statens vegvesen, NVDB (ATK-punkt) | Varje natt |
| `speed_no/<ruta>.bin` | Norges hastighetsgränser som kartrutor | Statens vegvesen, NVDB (Fartsgrense) | Söndagar |

Adress: `https://perohman.github.io/fartkamera-data/<fil>`

## Licens för data

- Kameror och hastighetsgränser: Trafikverket, öppna data.
- Norska kameror och hastighetsgränser: © Statens vegvesen, licens
  [NLOD](https://data.norge.no/nlod/no/2.0).
- `places.json`: © OpenStreetMap-bidragsgivare, licens
  [ODbL](https://opendatacommons.org/licenses/odbl/). Se
  [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright).

## Format

`cameras.json`:

```json
{
  "updated": "2026-12-06T02:17:00Z",
  "source": "Trafikverket",
  "count": 2034,
  "cameras": [
    { "id": "123", "name": "E4 Norrköping", "latitude": 58.59, "longitude": 16.18, "bearing": 45.0 }
  ]
}
```

`places.json` har en rad per plats: `[typ, latitud, longitud, namn]`, där typ är
`s` (skola), `k` (förskola) eller `h` (sjukhus).

Kartrutorna i `speed/` beskrivs överst i `build_speed.py`.

## Inställning (en gång)

1. **Nyckeln:** Settings → Secrets and variables → Actions → New repository secret.
   Namn: `TRAFIKVERKET_KEY`, värde: din nyckel från Trafikverket.
2. **Pages:** Settings → Pages → Source: *Deploy from a branch*, Branch: `gh-pages`, mapp `/`.
3. **Första körningen:** Actions → *Uppdatera kameror, hastighetsgränser och platser* → *Run workflow*.

## Köra lokalt

```bash
TRAFIKVERKET_KEY=din-nyckel python3 fetch_cameras.py
```

```bash
python3 fetch_places.py ut
```
