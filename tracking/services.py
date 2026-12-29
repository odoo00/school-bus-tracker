from math import asin, cos, radians, sin, sqrt

from django.db import IntegrityError
from django.utils import timezone

from .models import Alert, Bus, GPSPing, Trip


def haversine_m(lat1, lon1, lat2, lon2):
    radius_m = 6371000
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return 2 * radius_m * asin(sqrt(a))


def create_alert(*, bus, alert_type, message, trip=None, severity=Alert.SEVERITY_INFO):
    return Alert.objects.create(
        bus=bus,
        trip=trip,
        alert_type=alert_type,
        severity=severity,
        message=message,
    )


def ingest_position(*, bus, latitude, longitude, speed=0, heading=0, recorded_at=None, trip=None):
    recorded_at = recorded_at or timezone.now()
    try:
        ping, created = GPSPing.objects.get_or_create(
            bus=bus,
            recorded_at=recorded_at,
            defaults={
                'trip': trip,
                'latitude': latitude,
                'longitude': longitude,
                'speed': speed,
                'heading': heading,
            },
        )
    except IntegrityError:
        return None, False

    if not created:
        return ping, False

    if bus.last_seen_at is None or recorded_at >= bus.last_seen_at:
        bus.last_latitude = latitude
        bus.last_longitude = longitude
        bus.last_speed = speed
        bus.last_seen_at = recorded_at
        bus.save(update_fields=['last_latitude', 'last_longitude', 'last_speed', 'last_seen_at', 'updated_at'])

    if trip:
        evaluate_school_geofence(trip=trip, ping=ping)

    return ping, True


def evaluate_school_geofence(*, trip, ping):
    school = trip.school
    distance = haversine_m(ping.latitude, ping.longitude, school.latitude, school.longitude)
    inside = distance <= school.geofence_radius_m

    if inside and not trip.inside_school_geofence:
        trip.inside_school_geofence = True
        if trip.status == Trip.STATUS_IN_PROGRESS:
            trip.status = Trip.STATUS_ARRIVED
            trip.arrived_at = ping.recorded_at
        trip.save(update_fields=['inside_school_geofence', 'status', 'arrived_at'])
        create_alert(
            bus=trip.bus,
            trip=trip,
            alert_type=Alert.TYPE_GEOFENCE_ENTER,
            severity=Alert.SEVERITY_INFO,
            message=f'Bus {trip.bus.plate_number} entered the {school.name} zone',
        )
    elif not inside and trip.inside_school_geofence:
        trip.inside_school_geofence = False
        trip.save(update_fields=['inside_school_geofence'])
        create_alert(
            bus=trip.bus,
            trip=trip,
            alert_type=Alert.TYPE_GEOFENCE_EXIT,
            severity=Alert.SEVERITY_INFO,
            message=f'Bus {trip.bus.plate_number} left the {school.name} zone',
        )


def mark_late_trips(now=None):
    now = now or timezone.now()
    late_trips = Trip.objects.filter(
        status=Trip.STATUS_IN_PROGRESS,
        scheduled_end__lt=now,
    ).select_related('bus')
    created = 0
    for trip in late_trips:
        already_alerted = trip.alerts.filter(alert_type=Alert.TYPE_DELAYED).exists()
        trip.status = Trip.STATUS_DELAYED
        trip.save(update_fields=['status'])
        if not already_alerted:
            create_alert(
                bus=trip.bus,
                trip=trip,
                alert_type=Alert.TYPE_DELAYED,
                severity=Alert.SEVERITY_WARNING,
                message=f'Trip {trip.route.code} for bus {trip.bus.plate_number} exceeded its expected arrival time',
            )
            created += 1
    return created


def interpolate_path(path, progress):
    if not path:
        raise ValueError('Route path is empty')
    if len(path) == 1:
        return path[0]

    progress = max(0.0, min(1.0, progress))
    segments = []
    total = 0.0
    for index in range(len(path) - 1):
        start = path[index]
        end = path[index + 1]
        length = haversine_m(start[0], start[1], end[0], end[1])
        segments.append((start, end, length))
        total += length

    target = total * progress
    walked = 0.0
    for start, end, length in segments:
        if walked + length >= target and length > 0:
            ratio = (target - walked) / length
            return [
                start[0] + (end[0] - start[0]) * ratio,
                start[1] + (end[1] - start[1]) * ratio,
            ]
        walked += length
    return path[-1]
