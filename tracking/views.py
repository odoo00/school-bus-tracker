import json

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .models import Alert, Bus, Route, School, Trip
from .services import ingest_position, mark_late_trips

TRIP_STATUS_LABELS = {
    Trip.STATUS_SCHEDULED: 'Scheduled',
    Trip.STATUS_IN_PROGRESS: 'En route',
    Trip.STATUS_ARRIVED: 'Arrived at school',
    Trip.STATUS_COMPLETED: 'Completed',
    Trip.STATUS_DELAYED: 'Delayed',
    Trip.STATUS_CANCELLED: 'Cancelled',
}

BUS_STATUS_LABELS = {
    Bus.STATUS_ACTIVE: 'Active',
    Bus.STATUS_MAINTENANCE: 'Maintenance',
    Bus.STATUS_INACTIVE: 'Inactive',
}

TRIP_TYPE_LABELS = {
    Trip.TYPE_PICKUP: 'Morning pickup',
    Trip.TYPE_DROPOFF: 'Afternoon drop-off',
}

ALERT_TYPE_LABELS = dict(Alert.TYPE_CHOICES)


def dashboard(request):
    return render(request, 'tracking/dashboard.html')


@require_GET
def live_state(request):
    mark_late_trips()
    now = timezone.now()
    buses = list(Bus.objects.select_related('driver').all())
    active_trips = Trip.objects.filter(
        status__in=[Trip.STATUS_IN_PROGRESS, Trip.STATUS_DELAYED, Trip.STATUS_ARRIVED]
    ).select_related('bus', 'route', 'school')
    trips_by_bus = {trip.bus_id: trip for trip in active_trips}

    buses_payload = []
    for bus in buses:
        trip = trips_by_bus.get(bus.id)
        last_seen_seconds = None
        if bus.last_seen_at:
            last_seen_seconds = max(0, int((now - bus.last_seen_at).total_seconds()))
        buses_payload.append({
            'id': bus.id,
            'plate_number': bus.plate_number,
            'driver': bus.driver.name,
            'capacity': bus.capacity,
            'status': bus.status,
            'status_label': BUS_STATUS_LABELS.get(bus.status, bus.status),
            'latitude': bus.last_latitude,
            'longitude': bus.last_longitude,
            'speed': bus.last_speed or 0,
            'last_seen_seconds': last_seen_seconds,
            'trip': serialize_trip(trip) if trip else None,
        })

    routes_payload = []
    for route in Route.objects.filter(is_active=True).prefetch_related('stops'):
        routes_payload.append({
            'id': route.id,
            'name': route.name,
            'code': route.code,
            'color': route.color,
            'path': route.path,
            'stops': [
                {
                    'name': stop.name,
                    'latitude': stop.latitude,
                    'longitude': stop.longitude,
                    'sequence': stop.sequence,
                }
                for stop in route.stops.all()
            ],
        })

    school = School.objects.first()
    open_alerts = Alert.objects.filter(acknowledged_at__isnull=True).select_related('bus', 'trip')[:12]
    active_bus_count = sum(1 for bus in buses if bus.last_seen_at and (now - bus.last_seen_at).total_seconds() < 30)

    payload = {
        'server_time': now.isoformat(),
        'school': {
            'name': school.name,
            'latitude': school.latitude,
            'longitude': school.longitude,
            'geofence_radius_m': school.geofence_radius_m,
        } if school else None,
        'stats': {
            'total_buses': len(buses),
            'active_buses': active_bus_count,
            'live_trips': len(active_trips),
            'open_alerts': Alert.objects.filter(acknowledged_at__isnull=True).count(),
        },
        'routes': routes_payload,
        'buses': buses_payload,
        'alerts': [serialize_alert(alert) for alert in open_alerts],
        'trips': [serialize_trip(trip) for trip in active_trips.select_related('bus', 'route')],
    }
    return JsonResponse(payload)


def serialize_trip(trip):
    return {
        'id': trip.id,
        'bus': trip.bus.plate_number,
        'route': trip.route.code,
        'route_name': trip.route.name,
        'trip_type': trip.trip_type,
        'trip_type_label': TRIP_TYPE_LABELS.get(trip.trip_type, trip.trip_type),
        'status': trip.status,
        'status_label': TRIP_STATUS_LABELS.get(trip.status, trip.status),
        'passenger_count': trip.passenger_count,
        'scheduled_start': timezone.localtime(trip.scheduled_start).strftime('%H:%M'),
        'scheduled_end': timezone.localtime(trip.scheduled_end).strftime('%H:%M'),
        'is_late': trip.is_late,
    }


def serialize_alert(alert):
    return {
        'id': alert.id,
        'message': alert.message,
        'alert_type': alert.alert_type,
        'alert_type_label': str(ALERT_TYPE_LABELS.get(alert.alert_type, alert.alert_type)),
        'severity': alert.severity,
        'created_at': timezone.localtime(alert.created_at).strftime('%H:%M:%S'),
        'bus': alert.bus.plate_number,
    }


@csrf_exempt
@require_POST
def ingest_gps(request):
    token = request.headers.get('X-Ingest-Token', '')
    if token != settings.GPS_INGEST_TOKEN:
        return JsonResponse({'error': 'invalid ingest token'}, status=403)

    try:
        data = json.loads(request.body.decode('utf-8'))
        bus = Bus.objects.get(plate_number=data['plate_number'])
        latitude = float(data['latitude'])
        longitude = float(data['longitude'])
        speed = float(data.get('speed', 0))
        heading = float(data.get('heading', 0))
    except (KeyError, ValueError, TypeError, Bus.DoesNotExist, json.JSONDecodeError):
        return JsonResponse({'error': 'invalid payload'}, status=400)

    trip = Trip.objects.filter(
        bus=bus,
        status__in=[Trip.STATUS_IN_PROGRESS, Trip.STATUS_DELAYED, Trip.STATUS_ARRIVED],
    ).first()
    ping, created = ingest_position(
        bus=bus,
        trip=trip,
        latitude=latitude,
        longitude=longitude,
        speed=speed,
        heading=heading,
    )
    return JsonResponse({'created': created, 'ping_id': ping.id if ping else None}, status=201 if created else 200)
