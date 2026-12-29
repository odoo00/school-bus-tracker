from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from tracking.models import Bus, Driver, Route, School, Stop, Trip


class Command(BaseCommand):
    help = 'Create deterministic fictional school-fleet demo data.'

    def handle(self, *args, **options):
        school, _ = School.objects.update_or_create(
            name='Future International School (Demo)',
            defaults={
                'latitude': 21.42250,
                'longitude': 39.82620,
                'geofence_radius_m': 380,
            },
        )

        drivers_data = [
            ('Ahmed Hassan', '+966500000001', 'LIC-1001'),
            ('Mohammed Ali', '+966500000002', 'LIC-1002'),
            ('Yasser Omar', '+966500000003', 'LIC-1003'),
        ]
        drivers = []
        for name, phone, license_number in drivers_data:
            driver, _ = Driver.objects.update_or_create(
                license_number=license_number,
                defaults={'name': name, 'phone': phone, 'is_active': True},
            )
            drivers.append(driver)

        buses_data = [
            ('SB-101', 45, drivers[0]),
            ('SB-102', 45, drivers[1]),
            ('SB-103', 38, drivers[2]),
        ]
        buses = []
        for plate_number, capacity, driver in buses_data:
            bus, _ = Bus.objects.update_or_create(
                plate_number=plate_number,
                defaults={'capacity': capacity, 'driver': driver, 'status': Bus.STATUS_ACTIVE},
            )
            buses.append(bus)

        routes_data = [
            {
                'code': 'R1',
                'name': 'North District Line',
                'color': '#2563eb',
                'estimated_minutes': 18,
                'path': [
                    [21.45480, 39.81220],
                    [21.44750, 39.81750],
                    [21.43890, 39.82120],
                    [21.43100, 39.82410],
                    [21.42250, 39.82620],
                ],
                'stops': [
                    ('North Gate Stop', 21.45480, 39.81220, 1),
                    ('Central Stop', 21.43890, 39.82120, 2),
                    ('School Gate', 21.42250, 39.82620, 3),
                ],
            },
            {
                'code': 'R2',
                'name': 'East District Line',
                'color': '#7c3aed',
                'estimated_minutes': 22,
                'path': [
                    [21.41420, 39.86180],
                    [21.41610, 39.84920],
                    [21.41930, 39.83760],
                    [21.42250, 39.82620],
                ],
                'stops': [
                    ('East Ring Stop', 21.41420, 39.86180, 1),
                    ('Community Stop', 21.41930, 39.83760, 2),
                    ('School Gate', 21.42250, 39.82620, 3),
                ],
            },
            {
                'code': 'R3',
                'name': 'South District Line',
                'color': '#ea580c',
                'estimated_minutes': 20,
                'path': [
                    [21.39140, 39.80760],
                    [21.39920, 39.81280],
                    [21.40910, 39.81890],
                    [21.41680, 39.82260],
                    [21.42250, 39.82620],
                ],
                'stops': [
                    ('South Stop', 21.39140, 39.80760, 1),
                    ('Midtown Stop', 21.40910, 39.81890, 2),
                    ('School Gate', 21.42250, 39.82620, 3),
                ],
            },
        ]

        routes = []
        for item in routes_data:
            route, _ = Route.objects.update_or_create(
                code=item['code'],
                defaults={
                    'name': item['name'],
                    'color': item['color'],
                    'estimated_minutes': item['estimated_minutes'],
                    'path': item['path'],
                    'is_active': True,
                },
            )
            for name, latitude, longitude, sequence in item['stops']:
                Stop.objects.update_or_create(
                    route=route,
                    sequence=sequence,
                    defaults={'name': name, 'latitude': latitude, 'longitude': longitude},
                )
            routes.append(route)

        now = timezone.now().replace(second=0, microsecond=0)
        passenger_counts = [36, 31, 28]
        for index, (bus, route) in enumerate(zip(buses, routes)):
            scheduled_start = now - timedelta(minutes=4 + index)
            trip, _ = Trip.objects.update_or_create(
                bus=bus,
                route=route,
                school=school,
                trip_type=Trip.TYPE_PICKUP,
                defaults={
                    'scheduled_start': scheduled_start,
                    'scheduled_end': scheduled_start + timedelta(minutes=route.estimated_minutes),
                    'passenger_count': passenger_counts[index],
                    'status': Trip.STATUS_IN_PROGRESS,
                    'started_at': scheduled_start,
                    'inside_school_geofence': False,
                    'arrived_at': None,
                    'completed_at': None,
                },
            )

        self.stdout.write(self.style.SUCCESS('Demo data is ready: 1 school, 3 routes, 3 buses, and 3 live trips.'))
