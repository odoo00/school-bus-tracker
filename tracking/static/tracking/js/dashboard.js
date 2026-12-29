const i18n = window.I18N || {};

function text(key) {
    return i18n[key] || key;
}

const tripStatusLabels = {
    scheduled: text('scheduled'),
    in_progress: text('inProgress'),
    arrived: text('arrived'),
    completed: text('completed'),
    delayed: text('delayed'),
    cancelled: text('cancelled'),
};

const busStatusLabels = {
    active: text('active'),
    maintenance: text('maintenance'),
    inactive: text('inactive'),
};

const tripTypeLabels = {
    pickup: text('pickup'),
    dropoff: text('dropoff'),
};

const map = L.map('map', { zoomControl: true }).setView([21.4265, 39.8262], 14);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap contributors',
}).addTo(map);

const busMarkers = new Map();
let routesDrawn = false;
let schoolDrawn = false;

function escapeHtml(value) {
    return String(value ?? '')
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#039;');
}

function formatLastSeen(seconds) {
    if (seconds === null || seconds === undefined) return text('noSignal');
    if (seconds < 60) return `${seconds}${text('secondsAgo')}`;
    return `${Math.floor(seconds / 60)} ${text('minutesAgo')}`;
}

function drawStaticLayers(data) {
    if (!routesDrawn) {
        data.routes.forEach((route) => {
            const latLngs = route.path.map((point) => [point[0], point[1]]);
            L.polyline(latLngs, {
                color: route.color,
                weight: 5,
                opacity: 0.68,
            }).addTo(map).bindPopup(`${escapeHtml(route.code)} — ${escapeHtml(route.name)}`);

            route.stops.forEach((stop) => {
                L.circleMarker([stop.latitude, stop.longitude], {
                    radius: 6,
                    color: '#ffffff',
                    weight: 2,
                    fillColor: route.color,
                    fillOpacity: 1,
                }).addTo(map).bindPopup(`${escapeHtml(stop.sequence)}. ${escapeHtml(stop.name)}`);
            });
        });
        routesDrawn = true;
    }

    if (!schoolDrawn && data.school) {
        const schoolPoint = [data.school.latitude, data.school.longitude];
        L.marker(schoolPoint, {
            icon: L.divIcon({
                className: 'school-marker',
                html: '<span>S</span>',
                iconSize: [38, 38],
                iconAnchor: [19, 19],
            }),
        }).addTo(map).bindPopup(`<strong>${text('school')}:</strong> ${escapeHtml(data.school.name)}`);
        L.circle(schoolPoint, {
            radius: data.school.geofence_radius_m,
            color: '#16a34a',
            weight: 2,
            dashArray: '8 8',
            fillColor: '#22c55e',
            fillOpacity: 0.08,
        }).addTo(map).bindPopup(text('geofence'));
        schoolDrawn = true;
    }
}

function popupHtml(bus) {
    const trip = bus.trip;
    return `
        <div class="bus-popup">
            <strong>${escapeHtml(bus.plate_number)}</strong><br>
            ${text('driver')}: ${escapeHtml(bus.driver)}<br>
            ${text('speed')}: ${Math.round(bus.speed || 0)} ${text('kmh')}<br>
            ${trip ? `${text('route')}: ${escapeHtml(trip.route)} — ${escapeHtml(tripStatusLabels[trip.status] || trip.status)}` : busStatusLabels[bus.status] || bus.status}
        </div>
    `;
}

function updateBusMarkers(buses) {
    const seenIds = new Set();
    buses.forEach((bus) => {
        if (bus.latitude === null || bus.longitude === null) return;
        seenIds.add(bus.id);
        const position = [bus.latitude, bus.longitude];
        let marker = busMarkers.get(bus.id);
        if (!marker) {
            marker = L.marker(position, {
                icon: L.divIcon({
                    className: 'bus-marker',
                    html: `<span>${escapeHtml(bus.plate_number.replace(/\D/g, '').slice(-2) || 'B')}</span>`,
                    iconSize: [34, 34],
                    iconAnchor: [17, 17],
                }),
            }).addTo(map);
            busMarkers.set(bus.id, marker);
        } else {
            marker.setLatLng(position);
        }
        marker.setPopupContent(popupHtml(bus));
    });

    busMarkers.forEach((marker, busId) => {
        if (!seenIds.has(busId)) {
            map.removeLayer(marker);
            busMarkers.delete(busId);
        }
    });
}

function renderStats(stats) {
    document.getElementById('total-buses').textContent = stats.total_buses;
    document.getElementById('active-buses').textContent = stats.active_buses;
    document.getElementById('live-trips').textContent = stats.live_trips;
    document.getElementById('open-alerts').textContent = stats.open_alerts;
}

function renderBuses(buses) {
    const container = document.getElementById('bus-list');
    if (!buses.length) {
        container.innerHTML = `<div class="empty-state">${text('noBuses')}</div>`;
        return;
    }
    container.innerHTML = buses.map((bus) => {
        const trip = bus.trip;
        const stateKey = trip ? trip.status : bus.status;
        const stateLabel = trip ? tripStatusLabels[trip.status] : busStatusLabels[bus.status];
        return `
            <article class="bus-card">
                <div>
                    <strong>${escapeHtml(bus.plate_number)}</strong>
                    <span>${escapeHtml(bus.driver)}</span>
                </div>
                <div class="bus-meta">
                    <span class="status-badge status-${escapeHtml(stateKey)}">${escapeHtml(stateLabel || stateKey)}</span>
                    <small>${Math.round(bus.speed || 0)} ${text('kmh')} · ${formatLastSeen(bus.last_seen_seconds)}</small>
                </div>
            </article>
        `;
    }).join('');
}

function renderAlerts(alerts) {
    const container = document.getElementById('alert-list');
    if (!alerts.length) {
        container.innerHTML = `<div class="empty-state">${text('noAlerts')}</div>`;
        return;
    }
    container.innerHTML = alerts.map((alert) => `
        <article class="alert-card severity-${escapeHtml(alert.severity)}">
            <div>
                <strong>${escapeHtml(alert.alert_type_label)}</strong>
                <time>${escapeHtml(alert.created_at)}</time>
            </div>
            <p>${escapeHtml(alert.message)}</p>
        </article>
    `).join('');
}

function renderTrips(trips) {
    const body = document.getElementById('trips-body');
    if (!trips.length) {
        body.innerHTML = `<tr><td colspan="6" class="empty-cell">${text('noTrips')}</td></tr>`;
        return;
    }
    body.innerHTML = trips.map((trip) => `
        <tr>
            <td><strong>${escapeHtml(trip.bus)}</strong></td>
            <td>${escapeHtml(trip.route)} — ${escapeHtml(trip.route_name)}</td>
            <td>${escapeHtml(tripTypeLabels[trip.trip_type] || trip.trip_type_label)}</td>
            <td>${escapeHtml(trip.scheduled_start)} – ${escapeHtml(trip.scheduled_end)}</td>
            <td>${escapeHtml(trip.passenger_count)}</td>
            <td><span class="status-badge status-${escapeHtml(trip.status)}">${escapeHtml(tripStatusLabels[trip.status] || trip.status_label)}</span></td>
        </tr>
    `).join('');
}

async function refreshDashboard() {
    try {
        const response = await fetch('/api/live-state/', { headers: { Accept: 'application/json' } });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        drawStaticLayers(data);
        updateBusMarkers(data.buses);
        renderStats(data.stats);
        renderBuses(data.buses);
        renderAlerts(data.alerts);
        renderTrips(data.trips);
    } catch (error) {
        console.error('Failed to refresh dashboard', error);
    }
}

refreshDashboard();
setInterval(refreshDashboard, 2000);
