from django.contrib import admin

from .models import Alert, Bus, Driver, GPSPing, Route, School, Stop, Trip


class StopInline(admin.TabularInline):
    model = Stop
    extra = 0


@admin.register(Driver)
class DriverAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone', 'license_number', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'phone', 'license_number')


@admin.register(Bus)
class BusAdmin(admin.ModelAdmin):
    list_display = ('plate_number', 'driver', 'capacity', 'status', 'last_seen_at')
    list_filter = ('status',)
    search_fields = ('plate_number', 'driver__name')


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ('name', 'latitude', 'longitude', 'geofence_radius_m')


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'estimated_minutes', 'is_active')
    list_filter = ('is_active',)
    inlines = [StopInline]


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ('bus', 'route', 'trip_type', 'scheduled_start', 'status', 'passenger_count')
    list_filter = ('status', 'trip_type', 'route')
    search_fields = ('bus__plate_number',)


@admin.register(GPSPing)
class GPSPingAdmin(admin.ModelAdmin):
    list_display = ('bus', 'trip', 'latitude', 'longitude', 'speed', 'recorded_at')
    list_filter = ('bus',)
    readonly_fields = ('created_at',)


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ('message', 'alert_type', 'severity', 'created_at', 'acknowledged_at')
    list_filter = ('alert_type', 'severity')
    search_fields = ('message', 'bus__plate_number')
