import random
import time
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from tracking.models import Alert, Trip
from tracking.services import create_alert, ingest_position, interpolate_path


class Command(BaseCommand):
    help = 'Continuously simulate GPS movement for active school-bus trips.'

    def add_arguments(self, parser):
        parser.add_argument('--interval', type=float, default=2.0)
        parser.add_argument('--speed-scale', type=float, default=18.0)

    def handle(self, *args, **options):
        interval = options['interval']
        speed_scale = options['speed_scale']
        progress_by_trip = {}
        stop_until = {}
        stop_alerted = set()

        self.stdout.write(self.style.SUCCESS(f'GPS simulator started; interval={interval}s speed_scale={speed_scale}x'))

        while True:
            trips = list(
                Trip.objects.filter(status__in=[Trip.STATUS_IN_PROGRESS, Trip.STATUS_DELAYED, Trip.STATUS_ARRIVED])
                .select_related('bus', 'route', 'school')
            )
            if not trips:
                self.stdout.write('No live trips. Run python manage.py seed_demo first. Retrying...')
                time.sleep(5)
                continue

            for trip in trips:
                if trip.status == Trip.STATUS_ARRIVED and trip.arrived_at:
                    if timezone.now() - trip.arrived_at > timedelta(seconds=8):
                        self.reset_trip_for_continuous_demo(trip)
                        progress_by_trip[trip.id] = 0.0
                    continue

                progress = progress_by_trip.get(trip.id)
                if progress is None:
                    progress = 0.12 + (trip.id % 4) * 0.13

                increment = interval / (trip.route.estimated_minutes * 60) * speed_scale
                speed = random.uniform(28, 52)
                now_ts = time.time()

                if trip.route.code == 'R3' and 0.42 < progress < 0.55 and trip.id not in stop_alerted:
                    stop_until[trip.id] = now_ts + 14
                    stop_alerted.add(trip.id)
                    create_alert(
                        bus=trip.bus,
                        trip=trip,
                        alert_type=Alert.TYPE_STOP_DETECTED,
                        severity=Alert.SEVERITY_WARNING,
                        message=f'Bus {trip.bus.plate_number} stopped unexpectedly on route {trip.route.code}',
                    )

                if now_ts < stop_until.get(trip.id, 0):
                    speed = 0
                    increment = 0
                else:
                    progress += increment

                progress = min(progress, 1.0)
                latitude, longitude = interpolate_path(trip.route.path, progress)
                if progress < 1.0:
                    latitude += random.uniform(-0.00008, 0.00008)
                    longitude += random.uniform(-0.00008, 0.00008)

                ingest_position(
                    bus=trip.bus,
                    trip=trip,
                    latitude=latitude,
                    longitude=longitude,
                    speed=round(speed, 1),
                    heading=random.uniform(0, 359),
                )
                progress_by_trip[trip.id] = progress

            time.sleep(interval)

    def reset_trip_for_continuous_demo(self, trip):
        trip.status = Trip.STATUS_IN_PROGRESS
        trip.inside_school_geofence = False
        trip.arrived_at = None
        trip.completed_at = None
        trip.started_at = timezone.now()
        trip.scheduled_end = timezone.now() + timedelta(minutes=trip.route.estimated_minutes)
        trip.save(update_fields=[
            'status',
            'inside_school_geofence',
            'arrived_at',
            'completed_at',
            'started_at',
            'scheduled_end',
        ])
