# School Bus Tracking Control Center

Django, PostgreSQL, JavaScript, and Leaflet system for live school-fleet operations. It covers morning pickup and afternoon drop-off, bus and driver assignment, routes and stops, passenger count, GPS position, arrival time, delay status, school geofence events, and operational alerts.

The local run uses a GPS simulator and fictional fleet data so the dashboard can be reviewed without real student records.

## What the control center shows

- Where each bus is now, including last GPS time and speed
- Morning and afternoon trip status: scheduled, en route, arrived, delayed, completed
- Whether arrival is inside the scheduled window
- School geofence enter and exit
- Alerts for delay, lost GPS signal, and unusual stops
- English and Arabic operator screens

## Run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run_demo.sh
```

Open: <http://127.0.0.1:8000/>

The script starts PostgreSQL with Docker Compose, applies migrations, loads sample fleet data, starts the GPS simulator, and runs Django.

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

## Design notes

- PostgreSQL stores operational data and GPS history; latest bus state is kept on the bus row for fast dashboard reads.
- GPS ingestion is idempotent through a unique `(bus, recorded_at)` constraint.
- Geofence transitions generate operational alerts instead of forcing operators to watch raw map movement.
- Distance checks use the Haversine formula.
