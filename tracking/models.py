from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone


class Driver(models.Model):
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30, blank=True)
    license_number = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Bus(models.Model):
    STATUS_ACTIVE = 'active'
    STATUS_MAINTENANCE = 'maintenance'
    STATUS_INACTIVE = 'inactive'
    STATUS_CHOICES = [
        (STATUS_ACTIVE, _('Active')),
        (STATUS_MAINTENANCE, _('Maintenance')),
        (STATUS_INACTIVE, _('Inactive')),
    ]

    plate_number = models.CharField(max_length=30, unique=True)
    capacity = models.PositiveIntegerField(default=45)
    driver = models.ForeignKey(Driver, on_delete=models.PROTECT, related_name='buses')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    last_latitude = models.FloatField(null=True, blank=True)
    last_longitude = models.FloatField(null=True, blank=True)
    last_speed = models.FloatField(null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['plate_number']

    def __str__(self):
        return self.plate_number


class School(models.Model):
    name = models.CharField(max_length=150)
    latitude = models.FloatField()
    longitude = models.FloatField()
    geofence_radius_m = models.PositiveIntegerField(default=350)

    def __str__(self):
        return self.name


class Route(models.Model):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=20, unique=True)
    color = models.CharField(max_length=20, default='#2563eb')
    path = models.JSONField(help_text=_('Ordered list of [latitude, longitude] points'))
    estimated_minutes = models.PositiveIntegerField(default=30)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['code']

    def __str__(self):
        return f'{self.code} - {self.name}'


class Stop(models.Model):
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name='stops')
    name = models.CharField(max_length=120)
    latitude = models.FloatField()
    longitude = models.FloatField()
    sequence = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['route', 'sequence']
        unique_together = [('route', 'sequence')]

    def __str__(self):
        return f'{self.route.code}: {self.name}'


class Trip(models.Model):
    TYPE_PICKUP = 'pickup'
    TYPE_DROPOFF = 'dropoff'
    TYPE_CHOICES = [
        (TYPE_PICKUP, _('Morning pickup')),
        (TYPE_DROPOFF, _('Afternoon drop-off')),
    ]

    STATUS_SCHEDULED = 'scheduled'
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_ARRIVED = 'arrived'
    STATUS_COMPLETED = 'completed'
    STATUS_DELAYED = 'delayed'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_SCHEDULED, _('Scheduled')),
        (STATUS_IN_PROGRESS, _('En route')),
        (STATUS_ARRIVED, _('Arrived at school')),
        (STATUS_COMPLETED, _('Completed')),
        (STATUS_DELAYED, _('Delayed')),
        (STATUS_CANCELLED, _('Cancelled')),
    ]

    bus = models.ForeignKey(Bus, on_delete=models.PROTECT, related_name='trips')
    route = models.ForeignKey(Route, on_delete=models.PROTECT, related_name='trips')
    school = models.ForeignKey(School, on_delete=models.PROTECT, related_name='trips')
    trip_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=TYPE_PICKUP)
    scheduled_start = models.DateTimeField()
    scheduled_end = models.DateTimeField()
    passenger_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_SCHEDULED)
    inside_school_geofence = models.BooleanField(default=False)
    started_at = models.DateTimeField(null=True, blank=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-scheduled_start']
        indexes = [
            models.Index(fields=['status', 'scheduled_start']),
            models.Index(fields=['bus', 'status']),
        ]

    def __str__(self):
        return f'{self.bus.plate_number} / {self.route.code} / {self.scheduled_start:%H:%M}'

    @property
    def is_live(self):
        return self.status in {self.STATUS_IN_PROGRESS, self.STATUS_DELAYED, self.STATUS_ARRIVED}

    @property
    def is_late(self):
        return timezone.now() > self.scheduled_end and not self.completed_at


class GPSPing(models.Model):
    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name='gps_pings')
    trip = models.ForeignKey(Trip, on_delete=models.SET_NULL, null=True, blank=True, related_name='gps_pings')
    latitude = models.FloatField()
    longitude = models.FloatField()
    speed = models.FloatField(default=0)
    heading = models.FloatField(default=0)
    recorded_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-recorded_at']
        constraints = [
            models.UniqueConstraint(fields=['bus', 'recorded_at'], name='unique_bus_gps_timestamp'),
        ]
        indexes = [
            models.Index(fields=['bus', '-recorded_at']),
            models.Index(fields=['trip', '-recorded_at']),
        ]

    def __str__(self):
        return f'{self.bus.plate_number} @ {self.recorded_at:%H:%M:%S}'


class Alert(models.Model):
    TYPE_GEOFENCE_ENTER = 'geofence_enter'
    TYPE_GEOFENCE_EXIT = 'geofence_exit'
    TYPE_DELAYED = 'delayed'
    TYPE_STALE_GPS = 'stale_gps'
    TYPE_STOP_DETECTED = 'stop_detected'
    TYPE_CHOICES = [
        (TYPE_GEOFENCE_ENTER, _('Entered school zone')),
        (TYPE_GEOFENCE_EXIT, _('Left school zone')),
        (TYPE_DELAYED, _('Delayed')),
        (TYPE_STALE_GPS, _('GPS signal lost')),
        (TYPE_STOP_DETECTED, _('Unusual stop')),
    ]

    SEVERITY_INFO = 'info'
    SEVERITY_WARNING = 'warning'
    SEVERITY_CRITICAL = 'critical'
    SEVERITY_CHOICES = [
        (SEVERITY_INFO, _('Info')),
        (SEVERITY_WARNING, _('Warning')),
        (SEVERITY_CRITICAL, _('Critical')),
    ]

    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name='alerts')
    trip = models.ForeignKey(Trip, on_delete=models.SET_NULL, null=True, blank=True, related_name='alerts')
    alert_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default=SEVERITY_INFO)
    message = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['acknowledged_at', '-created_at']),
            models.Index(fields=['alert_type', '-created_at']),
        ]

    def __str__(self):
        return self.message
