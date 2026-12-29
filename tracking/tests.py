from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from .models import Alert, Bus, Driver, Route, School, Trip
from .services import ingest_position, interpolate_path


class TrackingServiceTests(TestCase):
    def setUp(self):
        self.driver = Driver.objects.create(name='Test Driver')
        self.bus = Bus.objects.create(plate_number='TEST-1', capacity=40, driver=self.driver)
        self.school = School.objects.create(
            name='Test School',
            latitude=21.4225,
            longitude=39.8262,
            geofence_radius_m=300,
        )
        self.route = Route.objects.create(
            name='Test Route',
            code='TR',
            path=[[21.4300, 39.8200], [21.4225, 39.8262]],
            estimated_minutes=15,
        )
        now = timezone.now()
        self.trip = Trip.objects.create(
            bus=self.bus,
            route=self.route,
            school=self.school,
            scheduled_start=now,
            scheduled_end=now + timedelta(minutes=15),
            status=Trip.STATUS_IN_PROGRESS,
        )

    def test_ingest_updates_latest_position_and_is_idempotent(self):
        recorded_at = timezone.now()
        first_ping, first_created = ingest_position(
            bus=self.bus,
            trip=self.trip,
            latitude=21.43,
            longitude=39.82,
            speed=40,
            recorded_at=recorded_at,
        )
        second_ping, second_created = ingest_position(
            bus=self.bus,
            trip=self.trip,
            latitude=21.43,
            longitude=39.82,
            speed=40,
            recorded_at=recorded_at,
        )

        self.assertTrue(first_created)
        self.assertFalse(second_created)
        self.assertEqual(first_ping.id, second_ping.id)
        self.bus.refresh_from_db()
        self.assertEqual(self.bus.last_latitude, 21.43)
        self.assertEqual(self.bus.last_speed, 40)

    def test_entering_school_geofence_creates_alert_and_marks_arrival(self):
        ingest_position(
            bus=self.bus,
            trip=self.trip,
            latitude=21.4225,
            longitude=39.8262,
            speed=10,
        )

        self.trip.refresh_from_db()
        self.assertTrue(self.trip.inside_school_geofence)
        self.assertEqual(self.trip.status, Trip.STATUS_ARRIVED)
        self.assertTrue(
            Alert.objects.filter(trip=self.trip, alert_type=Alert.TYPE_GEOFENCE_ENTER).exists()
        )

    def test_interpolate_path_returns_endpoints(self):
        path = self.route.path
        self.assertEqual(interpolate_path(path, 0), path[0])
        self.assertEqual(interpolate_path(path, 1), path[-1])
