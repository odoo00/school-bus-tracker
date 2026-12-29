# School Bus Tracking Control Center

A Django/PostgreSQL portfolio demo for live school-fleet operations. It simulates GPS positions and shows buses, routes, stops, trips, a school geofence, operational alerts, and bilingual English/Arabic UI support.

## Run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run_demo.sh
```

Open: <http://127.0.0.1:8000/>

The script starts PostgreSQL with Docker Compose, applies migrations, loads fictional demo data, starts the GPS simulator, and runs Django.

## Useful commands

```bash
# Tests
.venv/bin/python manage.py test

# GPS ingestion API example
curl -X POST http://127.0.0.1:8000/api/gps/ingest/ \
  -H 'Content-Type: application/json' \
  -H 'X-Ingest-Token: demo-ingest-token' \
  -d '{"plate_number":"SB-101","latitude":21.4300,"longitude":39.8200,"speed":38}'
```

## Demo talking points

- PostgreSQL stores operational data and GPS history; latest bus state is denormalized on the bus row for fast dashboard reads.
- GPS ingestion is idempotent through a unique `(bus, recorded_at)` constraint.
- Geofence transitions generate operational alerts instead of forcing operators to watch raw map movement.
- The UI is English by default and supports Arabic through Django i18n with automatic RTL layout.
- The simulator demonstrates live fleet behavior without real student or personal data.
