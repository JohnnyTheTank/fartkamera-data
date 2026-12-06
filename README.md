# fartkamera-data

Sveriges fartkameror som en färdig JSON-fil för appen Fartkamera.

- **Filen:** `https://perohman.github.io/fartkamera-data/cameras.json`
- **Uppdateras:** varje natt av GitHub Actions (`.github/workflows/update.yml`). Filen ändras bara när kamerorna ändras.
- **Källa:** Trafikverkets öppna API, objekttypen TrafficSafetyCamera.

## Format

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

## Inställning (en gång)

1. **Nyckeln:** Settings → Secrets and variables → Actions → New repository secret.
   Namn: `TRAFIKVERKET_KEY`, värde: din nyckel från Trafikverket.
2. **Pages:** Settings → Pages → Source: *Deploy from a branch*, Branch: `main`, mapp `/docs`.
3. **Första körningen:** Actions → *Uppdatera kameror* → *Run workflow*.

## Köra lokalt

```bash
TRAFIKVERKET_KEY=din-nyckel python3 fetch_cameras.py
```
