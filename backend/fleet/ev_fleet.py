from decimal import Decimal

from django.db.models import Avg, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership

from .models import (
    EVBatteryHealthLog,
    EVChargingCost,
    EVChargingSession,
    EVChargingStation,
    EVRangeEstimate,
    EVRoutePlan,
    FleetVehicle,
)

# =============================================================================
# EV CHARGING STATION APIs
# =============================================================================


class EVChargingStationListCreate(APIView):
    """GET/POST /api/v1/fleet/ev/stations — List and create EV charging stations."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        stations = EVChargingStation.objects.filter(tenant=request.tenant)

        status = request.query_params.get('status')
        network = request.query_params.get('network')
        city = request.query_params.get('city')
        near_lat = request.query_params.get('lat')
        near_lng = request.query_params.get('lng')
        radius_km = int(request.query_params.get('radius_km', '50'))

        if status:
            stations = stations.filter(status=status)
        if network:
            stations = stations.filter(network__icontains=network)
        if city:
            stations = stations.filter(city__icontains=city)

        # Geospatial search (simplified - in production use PostGIS)
        if near_lat and near_lng:
            try:
                lat = Decimal(near_lat)
                lng = Decimal(near_lng)
                # Simple bounding box filter
                lat_range = Decimal(str(radius_km / 111.0))
                lng_range = Decimal(str(radius_km / (111.0 * abs(lat / 180 * 3.14159))))
                stations = stations.filter(
                    latitude__gte=lat - lat_range,
                    latitude__lte=lat + lat_range,
                    longitude__gte=lng - lng_range,
                    longitude__lte=lng + lng_range,
                )
            except:
                pass

        stations = stations.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = stations.count()
        items = stations[start:end]

        results = []
        for s in items:
            results.append(
                {
                    'id': str(s.id),
                    'station_id': s.station_id,
                    'name': s.name,
                    'network': s.network,
                    'address': s.address,
                    'city': s.city,
                    'state': s.state,
                    'latitude': str(s.latitude),
                    'longitude': str(s.longitude),
                    'connector_types': s.connector_types,
                    'power_output_kw': str(s.power_output_kw),
                    'number_of_ports': s.number_of_ports,
                    'pricing_per_kwh': str(s.pricing_per_kwh) if s.pricing_per_kwh else None,
                    'access_type': s.access_type,
                    'status': s.status,
                    'is_24x7': s.is_24x7,
                    'provider': s.provider,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create charging stations.')

        station = EVChargingStation.objects.create(
            tenant=request.tenant,
            station_id=request.data.get('station_id', '').strip(),
            name=request.data.get('name', '').strip(),
            network=request.data.get('network', '').strip(),
            latitude=Decimal(request.data.get('latitude')),
            longitude=Decimal(request.data.get('longitude')),
            address=request.data.get('address', '').strip(),
            city=request.data.get('city', '').strip(),
            state=request.data.get('state', '').strip(),
            pincode=request.data.get('pincode', '').strip(),
            connector_types=request.data.get('connector_types', []),
            power_output_kw=Decimal(str(request.data.get('power_output_kw', '0'))),
            number_of_ports=int(request.data.get('number_of_ports', 1)),
            voltage_v=int(request.data.get('voltage_v', 0)) if request.data.get('voltage_v') else None,
            max_current_a=int(request.data.get('max_current_a', 0)) if request.data.get('max_current_a') else None,
            pricing_per_kwh=Decimal(str(request.data['pricing_per_kwh']))
            if request.data.get('pricing_per_kwh')
            else None,
            pricing_per_minute=Decimal(str(request.data['pricing_per_minute']))
            if request.data.get('pricing_per_minute')
            else None,
            session_fee=Decimal(str(request.data['session_fee'])) if request.data.get('session_fee') else None,
            currency=request.data.get('currency', 'INR'),
            access_type=request.data.get('access_type', 'PUBLIC'),
            access_restrictions=request.data.get('access_restrictions', '').strip(),
            is_24x7=request.data.get('is_24x7', True),
            operating_hours=request.data.get('operating_hours', {}),
            provider=request.data.get('provider', '').strip(),
            provider_station_id=request.data.get('provider_station_id', '').strip(),
            api_endpoint=request.data.get('api_endpoint', '').strip(),
            api_credentials=request.data.get('api_credentials', {}),
            notes=request.data.get('notes', '').strip(),
            created_by=request.user,
        )

        return Response({'id': str(station.id), 'message': 'Charging station created successfully'}, status=201)


class EVChargingStationDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, station_id):
        station = get_object_or_404(EVChargingStation.objects.filter(tenant=request.tenant), id=station_id)
        return Response(
            {
                'id': str(station.id),
                'station_id': station.station_id,
                'name': station.name,
                'network': station.network,
                'latitude': str(station.latitude),
                'longitude': str(station.longitude),
                'address': station.address,
                'city': station.city,
                'state': station.state,
                'pincode': station.pincode,
                'connector_types': station.connector_types,
                'power_output_kw': str(station.power_output_kw),
                'number_of_ports': station.number_of_ports,
                'voltage_v': station.voltage_v,
                'max_current_a': station.max_current_a,
                'pricing_per_kwh': str(station.pricing_per_kwh) if station.pricing_per_kwh else None,
                'pricing_per_minute': str(station.pricing_per_minute) if station.pricing_per_minute else None,
                'session_fee': str(station.session_fee) if station.session_fee else None,
                'currency': station.currency,
                'access_type': station.access_type,
                'access_restrictions': station.access_restrictions,
                'status': station.status,
                'is_24x7': station.is_24x7,
                'operating_hours': station.operating_hours,
                'provider': station.provider,
                'provider_station_id': station.provider_station_id,
                'last_status_update': station.last_status_update.isoformat() if station.last_status_update else None,
            }
        )

    def put(self, request, station_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update charging stations.')

        station = get_object_or_404(EVChargingStation.objects.filter(tenant=request.tenant), id=station_id)

        station.name = request.data.get('name', station.name).strip()
        station.network = request.data.get('network', station.network).strip()
        station.address = request.data.get('address', station.address).strip()
        station.city = request.data.get('city', station.city).strip()
        station.state = request.data.get('state', station.state).strip()
        station.pincode = request.data.get('pincode', station.pincode).strip()
        station.connector_types = request.data.get('connector_types', station.connector_types)
        station.power_output_kw = Decimal(str(request.data.get('power_output_kw', station.power_output_kw)))
        station.number_of_ports = int(request.data.get('number_of_ports', station.number_of_ports))
        station.pricing_per_kwh = (
            Decimal(str(request.data['pricing_per_kwh']))
            if request.data.get('pricing_per_kwh')
            else station.pricing_per_kwh
        )
        station.pricing_per_minute = (
            Decimal(str(request.data['pricing_per_minute']))
            if request.data.get('pricing_per_minute')
            else station.pricing_per_minute
        )
        station.session_fee = (
            Decimal(str(request.data['session_fee'])) if request.data.get('session_fee') else station.session_fee
        )
        station.currency = request.data.get('currency', station.currency)
        station.access_type = request.data.get('access_type', station.access_type)
        station.access_restrictions = request.data.get('access_restrictions', station.access_restrictions).strip()
        station.status = request.data.get('status', station.status)
        station.is_24x7 = request.data.get('is_24x7', station.is_24x7)
        station.operating_hours = request.data.get('operating_hours', station.operating_hours)
        station.provider = request.data.get('provider', station.provider).strip()
        station.provider_station_id = request.data.get('provider_station_id', station.provider_station_id).strip()
        station.notes = request.data.get('notes', station.notes).strip()
        station.save()

        return Response({'message': 'Charging station updated successfully'})

    def delete(self, request, station_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete charging stations.')

        station = get_object_or_404(EVChargingStation.objects.filter(tenant=request.tenant), id=station_id)
        if station.charging_sessions.exists():
            raise ValidationError({'error': 'Cannot delete station with existing charging sessions.'})
        station.delete()
        return Response({'message': 'Charging station deleted successfully'})


# =============================================================================
# EV CHARGING SESSION APIs
# =============================================================================


class EVChargingSessionListCreate(APIView):
    """GET/POST /api/v1/fleet/ev/sessions — List and create charging sessions."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        sessions = EVChargingSession.objects.filter(tenant=request.tenant).select_related(
            'vehicle', 'charging_station', 'trip'
        )

        vehicle_id = request.query_params.get('vehicle_id')
        station_id = request.query_params.get('station_id')
        status = request.query_params.get('status')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if vehicle_id:
            sessions = sessions.filter(vehicle_id=vehicle_id)
        if station_id:
            sessions = sessions.filter(charging_station_id=station_id)
        if status:
            sessions = sessions.filter(status=status)
        if date_from:
            sessions = sessions.filter(session_start__date__gte=date_from)
        if date_to:
            sessions = sessions.filter(session_start__date__lte=date_to)

        sessions = sessions.order_by('-session_start')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = sessions.count()
        items = sessions[start:end]

        results = []
        for s in items:
            results.append(
                {
                    'id': str(s.id),
                    'vehicle_id': str(s.vehicle_id),
                    'vehicle_reg': s.vehicle.registration_number if s.vehicle else None,
                    'station_id': str(s.charging_station_id) if s.charging_station_id else None,
                    'station_name': s.charging_station.name if s.charging_station else None,
                    'session_id': s.session_id,
                    'session_start': s.session_start.isoformat(),
                    'session_end': s.session_end.isoformat() if s.session_end else None,
                    'energy_delivered_kwh': str(s.energy_delivered_kwh),
                    'initial_soc_pct': str(s.initial_soc_pct) if s.initial_soc_pct else None,
                    'final_soc_pct': str(s.final_soc_pct) if s.final_soc_pct else None,
                    'avg_power_kw': str(s.avg_power_kw) if s.avg_power_kw else None,
                    'peak_power_kw': str(s.peak_power_kw) if s.peak_power_kw else None,
                    'charging_duration_minutes': s.charging_duration_minutes,
                    'total_duration_minutes': s.total_duration_minutes,
                    'energy_cost': str(s.energy_cost),
                    'total_cost': str(s.total_cost),
                    'status': s.status,
                    'payment_method': s.payment_method,
                    'paid_at': s.paid_at.isoformat() if s.paid_at else None,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE, Membership.Role.DRIVER}
        if role not in allowed:
            raise PermissionDenied('Only authorized users can create charging sessions.')

        vehicle_id = request.data.get('vehicle_id')
        if not vehicle_id:
            raise ValidationError({'vehicle_id': 'Vehicle is required.'})

        vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)

        station_id = request.data.get('charging_station_id')
        if station_id:
            station = get_object_or_404(EVChargingStation.objects.filter(tenant=request.tenant), id=station_id)
        else:
            station = None

        session = EVChargingSession.objects.create(
            tenant=request.tenant,
            vehicle=vehicle,
            charging_station=station,
            trip_id=request.data.get('trip_id') or None,
            session_id=request.data.get('session_id', '').strip(),
            session_start=request.data.get('session_start', timezone.now()),
            energy_delivered_kwh=Decimal(str(request.data.get('energy_delivered_kwh', '0'))),
            energy_start_kwh=Decimal(str(request.data['energy_start_kwh']))
            if request.data.get('energy_start_kwh')
            else None,
            energy_end_kwh=Decimal(str(request.data['energy_end_kwh'])) if request.data.get('energy_end_kwh') else None,
            initial_soc_pct=Decimal(str(request.data['initial_soc_pct']))
            if request.data.get('initial_soc_pct')
            else None,
            final_soc_pct=Decimal(str(request.data['final_soc_pct'])) if request.data.get('final_soc_pct') else None,
            avg_power_kw=Decimal(str(request.data['avg_power_kw'])) if request.data.get('avg_power_kw') else None,
            peak_power_kw=Decimal(str(request.data['peak_power_kw'])) if request.data.get('peak_power_kw') else None,
            avg_charging_rate_kw=Decimal(str(request.data['avg_charging_rate_kw']))
            if request.data.get('avg_charging_rate_kw')
            else None,
            charging_duration_minutes=int(request.data.get('charging_duration_minutes', 0)),
            total_duration_minutes=int(request.data.get('total_duration_minutes', 0)),
            energy_cost=Decimal(str(request.data.get('energy_cost', '0'))),
            session_fee=Decimal(str(request.data.get('session_fee', '0'))),
            total_cost=Decimal(str(request.data.get('total_cost', '0'))),
            status=EVChargingSession.Status.INITIATED,
            payment_method=request.data.get('payment_method', '').strip(),
            payment_reference=request.data.get('payment_reference', '').strip(),
            start_latitude=Decimal(str(request.data['start_latitude'])) if request.data.get('start_latitude') else None,
            start_longitude=Decimal(str(request.data['start_longitude']))
            if request.data.get('start_longitude')
            else None,
            end_latitude=Decimal(str(request.data['end_latitude'])) if request.data.get('end_latitude') else None,
            end_longitude=Decimal(str(request.data['end_longitude'])) if request.data.get('end_longitude') else None,
            ambient_temperature_c=Decimal(str(request.data['ambient_temperature_c']))
            if request.data.get('ambient_temperature_c')
            else None,
            battery_temperature_c=Decimal(str(request.data['battery_temperature_c']))
            if request.data.get('battery_temperature_c')
            else None,
        )

        return Response({'id': str(session.id), 'message': 'Charging session created successfully'}, status=201)


class EVChargingSessionDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, session_id):
        session = get_object_or_404(
            EVChargingSession.objects.select_related('vehicle', 'charging_station', 'trip').filter(
                tenant=request.tenant
            ),
            id=session_id,
        )
        return Response(
            {
                'id': str(session.id),
                'vehicle_id': str(session.vehicle_id),
                'vehicle_reg': session.vehicle.registration_number if session.vehicle else None,
                'station_id': str(session.charging_station_id) if session.charging_station_id else None,
                'station_name': session.charging_station.name if session.charging_station else None,
                'session_id': session.session_id,
                'session_start': session.session_start.isoformat(),
                'session_end': session.session_end.isoformat() if session.session_end else None,
                'energy_delivered_kwh': str(session.energy_delivered_kwh),
                'energy_start_kwh': str(session.energy_start_kwh) if session.energy_start_kwh else None,
                'energy_end_kwh': str(session.energy_end_kwh) if session.energy_end_kwh else None,
                'initial_soc_pct': str(session.initial_soc_pct) if session.initial_soc_pct else None,
                'final_soc_pct': str(session.final_soc_pct) if session.final_soc_pct else None,
                'avg_power_kw': str(session.avg_power_kw) if session.avg_power_kw else None,
                'peak_power_kw': str(session.peak_power_kw) if session.peak_power_kw else None,
                'avg_charging_rate_kw': str(session.avg_charging_rate_kw) if session.avg_charging_rate_kw else None,
                'charging_duration_minutes': session.charging_duration_minutes,
                'total_duration_minutes': session.total_duration_minutes,
                'energy_cost': str(session.energy_cost),
                'session_fee': str(session.session_fee),
                'total_cost': str(session.total_cost),
                'status': session.status,
                'payment_method': session.payment_method,
                'payment_reference': session.payment_reference,
                'paid_at': session.paid_at.isoformat() if session.paid_at else None,
            }
        )

    def put(self, request, session_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update charging sessions.')

        session = get_object_or_404(EVChargingSession.objects.filter(tenant=request.tenant), id=session_id)

        action = request.data.get('action')
        if action == 'complete':
            if session.status != EVChargingSession.Status.CHARGING:
                raise ValidationError({'error': 'Only charging sessions can be completed.'})
            session.status = EVChargingSession.Status.COMPLETED
            session.session_end = timezone.now()
            session.energy_delivered_kwh = Decimal(
                str(request.data.get('energy_delivered_kwh', session.energy_delivered_kwh))
            )
            session.final_soc_pct = (
                Decimal(str(request.data['final_soc_pct']))
                if request.data.get('final_soc_pct')
                else session.final_soc_pct
            )
            session.charging_duration_minutes = int(
                request.data.get('charging_duration_minutes', session.charging_duration_minutes)
            )
            session.energy_cost = Decimal(str(request.data.get('energy_cost', session.energy_cost)))
            session.total_cost = Decimal(str(request.data.get('total_cost', session.total_cost)))
            session.save(
                update_fields=[
                    'status',
                    'session_end',
                    'energy_delivered_kwh',
                    'final_soc_pct',
                    'charging_duration_minutes',
                    'energy_cost',
                    'total_cost',
                    'updated_at',
                ]
            )

        elif action == 'fail':
            session.status = EVChargingSession.Status.FAILED
            session.failure_reason = request.data.get('failure_reason', '').strip()
            session.save(update_fields=['status', 'failure_reason', 'updated_at'])

        elif action == 'cancel':
            session.status = EVChargingSession.Status.CANCELLED
            session.save(update_fields=['status', 'updated_at'])

        else:
            # Regular update
            session.session_end = request.data.get('session_end') or session.session_end
            session.energy_delivered_kwh = Decimal(
                str(request.data.get('energy_delivered_kwh', session.energy_delivered_kwh))
            )
            session.final_soc_pct = (
                Decimal(str(request.data['final_soc_pct']))
                if request.data.get('final_soc_pct')
                else session.final_soc_pct
            )
            session.avg_power_kw = (
                Decimal(str(request.data['avg_power_kw'])) if request.data.get('avg_power_kw') else session.avg_power_kw
            )
            session.peak_power_kw = (
                Decimal(str(request.data['peak_power_kw']))
                if request.data.get('peak_power_kw')
                else session.peak_power_kw
            )
            session.charging_duration_minutes = int(
                request.data.get('charging_duration_minutes', session.charging_duration_minutes)
            )
            session.energy_cost = Decimal(str(request.data.get('energy_cost', session.energy_cost)))
            session.total_cost = Decimal(str(request.data.get('total_cost', session.total_cost)))
            session.status = request.data.get('status', session.status)
            session.payment_method = request.data.get('payment_method', session.payment_method).strip()
            session.payment_reference = request.data.get('payment_reference', session.payment_reference).strip()
            session.paid_at = request.data.get('paid_at') or session.paid_at
            session.save()

        return Response({'message': 'Charging session updated successfully'})


# =============================================================================
# EV BATTERY HEALTH APIs
# =============================================================================


class EVBatteryHealthLogListCreate(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        logs = EVBatteryHealthLog.objects.filter(tenant=request.tenant).select_related('vehicle', 'measured_by')

        vehicle_id = request.query_params.get('vehicle_id')
        measurement_type = request.query_params.get('measurement_type')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if vehicle_id:
            logs = logs.filter(vehicle_id=vehicle_id)
        if measurement_type:
            logs = logs.filter(measurement_type=measurement_type)
        if date_from:
            logs = logs.filter(measured_at__date__gte=date_from)
        if date_to:
            logs = logs.filter(measured_at__date__lte=date_to)

        logs = logs.order_by('-measured_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = logs.count()
        items = logs[start:end]

        results = []
        for log in items:
            results.append(
                {
                    'id': str(log.id),
                    'vehicle_id': str(log.vehicle_id),
                    'vehicle_reg': log.vehicle.registration_number if log.vehicle else None,
                    'measured_at': log.measured_at.isoformat(),
                    'measurement_type': log.measurement_type,
                    'soh_pct': str(log.soh_pct),
                    'soh_confidence': str(log.soh_confidence) if log.soh_confidence else None,
                    'cycle_count': log.cycle_count,
                    'equivalent_full_cycles': str(log.equivalent_full_cycles) if log.equivalent_full_cycles else None,
                    'nominal_capacity_kwh': str(log.nominal_capacity_kwh) if log.nominal_capacity_kwh else None,
                    'usable_capacity_kwh': str(log.usable_capacity_kwh) if log.usable_capacity_kwh else None,
                    'capacity_loss_pct': str(log.capacity_loss_pct),
                    'cell_voltage_min_v': str(log.cell_voltage_min_v) if log.cell_voltage_min_v else None,
                    'cell_voltage_max_v': str(log.cell_voltage_max_v) if log.cell_voltage_max_v else None,
                    'pack_temp_avg_c': str(log.pack_temp_avg_c) if log.pack_temp_avg_c else None,
                    'internal_resistance_mohm': str(log.internal_resistance_mohm)
                    if log.internal_resistance_mohm
                    else None,
                    'degradation_rate_pct_per_year': str(log.degradation_rate_pct_per_year)
                    if log.degradation_rate_pct_per_year
                    else None,
                    'projected_eol_date': str(log.projected_eol_date) if log.projected_eol_date else None,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create battery health logs.')

        vehicle_id = request.data.get('vehicle_id')
        if not vehicle_id:
            raise ValidationError({'vehicle_id': 'Vehicle is required.'})

        vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)

        log = EVBatteryHealthLog.objects.create(
            tenant=request.tenant,
            vehicle=vehicle,
            measured_at=request.data.get('measured_at', timezone.now()),
            measurement_type=request.data.get('measurement_type', 'BMS_REPORT'),
            soh_pct=Decimal(str(request.data.get('soh_pct', '100'))),
            soh_confidence=Decimal(str(request.data['soh_confidence'])) if request.data.get('soh_confidence') else None,
            cycle_count=int(request.data['cycle_count']) if request.data.get('cycle_count') else None,
            equivalent_full_cycles=Decimal(str(request.data['equivalent_full_cycles']))
            if request.data.get('equivalent_full_cycles')
            else None,
            nominal_capacity_kwh=Decimal(str(request.data['nominal_capacity_kwh']))
            if request.data.get('nominal_capacity_kwh')
            else None,
            usable_capacity_kwh=Decimal(str(request.data['usable_capacity_kwh']))
            if request.data.get('usable_capacity_kwh')
            else None,
            capacity_loss_pct=Decimal(str(request.data.get('capacity_loss_pct', '0'))),
            cell_voltage_min_v=Decimal(str(request.data['cell_voltage_min_v']))
            if request.data.get('cell_voltage_min_v')
            else None,
            cell_voltage_max_v=Decimal(str(request.data['cell_voltage_max_v']))
            if request.data.get('cell_voltage_max_v')
            else None,
            cell_voltage_avg_v=Decimal(str(request.data['cell_voltage_avg_v']))
            if request.data.get('cell_voltage_avg_v')
            else None,
            cell_impedance_max_mohm=Decimal(str(request.data['cell_impedance_max_mohm']))
            if request.data.get('cell_impedance_max_mohm')
            else None,
            cell_temp_min_c=Decimal(str(request.data['cell_temp_min_c']))
            if request.data.get('cell_temp_min_c')
            else None,
            cell_temp_max_c=Decimal(str(request.data['cell_temp_max_c']))
            if request.data.get('cell_temp_max_c')
            else None,
            cell_temp_avg_c=Decimal(str(request.data['cell_temp_avg_c']))
            if request.data.get('cell_temp_avg_c')
            else None,
            pack_temp_min_c=Decimal(str(request.data['pack_temp_min_c']))
            if request.data.get('pack_temp_min_c')
            else None,
            pack_temp_max_c=Decimal(str(request.data['pack_temp_max_c']))
            if request.data.get('pack_temp_max_c')
            else None,
            pack_temp_avg_c=Decimal(str(request.data['pack_temp_avg_c']))
            if request.data.get('pack_temp_avg_c')
            else None,
            internal_resistance_mohm=Decimal(str(request.data['internal_resistance_mohm']))
            if request.data.get('internal_resistance_mohm')
            else None,
            dc_resistance_mohm=Decimal(str(request.data['dc_resistance_mohm']))
            if request.data.get('dc_resistance_mohm')
            else None,
            source_device=request.data.get('source_device', '').strip(),
            source_reference=request.data.get('source_reference', '').strip(),
            degradation_rate_pct_per_year=Decimal(str(request.data['degradation_rate_pct_per_year']))
            if request.data.get('degradation_rate_pct_per_year')
            else None,
            projected_eol_date=request.data.get('projected_eol_date') or None,
            notes=request.data.get('notes', '').strip(),
            measured_by=request.user,
        )

        # Update vehicle battery health
        vehicle.battery_health_pct = Decimal(str(request.data.get('soh_pct', '100')))
        vehicle.battery_cycle_count = int(request.data.get('cycle_count', 0))
        vehicle.save(update_fields=['battery_health_pct', 'battery_cycle_count', 'updated_at'])

        return Response({'id': str(log.id), 'message': 'Battery health log created successfully'}, status=201)


class EVBatteryHealthLogDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, log_id):
        log = get_object_or_404(
            EVBatteryHealthLog.objects.select_related('vehicle', 'measured_by').filter(tenant=request.tenant),
            id=log_id,
        )
        return Response(
            {
                'id': str(log.id),
                'vehicle_id': str(log.vehicle_id),
                'vehicle_reg': log.vehicle.registration_number if log.vehicle else None,
                'measured_at': log.measured_at.isoformat(),
                'measurement_type': log.measurement_type,
                'soh_pct': str(log.soh_pct),
                'soh_confidence': str(log.soh_confidence) if log.soh_confidence else None,
                'cycle_count': log.cycle_count,
                'equivalent_full_cycles': str(log.equivalent_full_cycles) if log.equivalent_full_cycles else None,
                'nominal_capacity_kwh': str(log.nominal_capacity_kwh) if log.nominal_capacity_kwh else None,
                'usable_capacity_kwh': str(log.usable_capacity_kwh) if log.usable_capacity_kwh else None,
                'capacity_loss_pct': str(log.capacity_loss_pct),
                'cell_voltage_min_v': str(log.cell_voltage_min_v) if log.cell_voltage_min_v else None,
                'cell_voltage_max_v': str(log.cell_voltage_max_v) if log.cell_voltage_max_v else None,
                'cell_voltage_avg_v': str(log.cell_voltage_avg_v) if log.cell_voltage_avg_v else None,
                'cell_impedance_max_mohm': str(log.cell_impedance_max_mohm) if log.cell_impedance_max_mohm else None,
                'cell_temp_min_c': str(log.cell_temp_min_c) if log.cell_temp_min_c else None,
                'cell_temp_max_c': str(log.cell_temp_max_c) if log.cell_temp_max_c else None,
                'cell_temp_avg_c': str(log.cell_temp_avg_c) if log.cell_temp_avg_c else None,
                'pack_temp_min_c': str(log.pack_temp_min_c) if log.pack_temp_min_c else None,
                'pack_temp_max_c': str(log.pack_temp_max_c) if log.pack_temp_max_c else None,
                'pack_temp_avg_c': str(log.pack_temp_avg_c) if log.pack_temp_avg_c else None,
                'internal_resistance_mohm': str(log.internal_resistance_mohm) if log.internal_resistance_mohm else None,
                'dc_resistance_mohm': str(log.dc_resistance_mohm) if log.dc_resistance_mohm else None,
                'source_device': log.source_device,
                'source_reference': log.source_reference,
                'degradation_rate_pct_per_year': str(log.degradation_rate_pct_per_year)
                if log.degradation_rate_pct_per_year
                else None,
                'projected_eol_date': str(log.projected_eol_date) if log.projected_eol_date else None,
                'notes': log.notes,
            }
        )

    def put(self, request, log_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update battery health logs.')

        log = get_object_or_404(EVBatteryHealthLog.objects.filter(tenant=request.tenant), id=log_id)

        log.soh_pct = Decimal(str(request.data.get('soh_pct', log.soh_pct)))
        log.soh_confidence = (
            Decimal(str(request.data['soh_confidence'])) if request.data.get('soh_confidence') else log.soh_confidence
        )
        log.cycle_count = (
            int(request.data.get('cycle_count', log.cycle_count))
            if request.data.get('cycle_count')
            else log.cycle_count
        )
        log.equivalent_full_cycles = (
            Decimal(str(request.data['equivalent_full_cycles']))
            if request.data.get('equivalent_full_cycles')
            else log.equivalent_full_cycles
        )
        log.nominal_capacity_kwh = (
            Decimal(str(request.data['nominal_capacity_kwh']))
            if request.data.get('nominal_capacity_kwh')
            else log.nominal_capacity_kwh
        )
        log.usable_capacity_kwh = (
            Decimal(str(request.data['usable_capacity_kwh']))
            if request.data.get('usable_capacity_kwh')
            else log.usable_capacity_kwh
        )
        log.capacity_loss_pct = Decimal(str(request.data.get('capacity_loss_pct', log.capacity_loss_pct)))
        log.cell_voltage_min_v = (
            Decimal(str(request.data['cell_voltage_min_v']))
            if request.data.get('cell_voltage_min_v')
            else log.cell_voltage_min_v
        )
        log.cell_voltage_max_v = (
            Decimal(str(request.data['cell_voltage_max_v']))
            if request.data.get('cell_voltage_max_v')
            else log.cell_voltage_max_v
        )
        log.cell_voltage_avg_v = (
            Decimal(str(request.data['cell_voltage_avg_v']))
            if request.data.get('cell_voltage_avg_v')
            else log.cell_voltage_avg_v
        )
        log.cell_impedance_max_mohm = (
            Decimal(str(request.data['cell_impedance_max_mohm']))
            if request.data.get('cell_impedance_max_mohm')
            else log.cell_impedance_max_mohm
        )
        log.cell_temp_min_c = (
            Decimal(str(request.data['cell_temp_min_c']))
            if request.data.get('cell_temp_min_c')
            else log.cell_temp_min_c
        )
        log.cell_temp_max_c = (
            Decimal(str(request.data['cell_temp_max_c']))
            if request.data.get('cell_temp_max_c')
            else log.cell_temp_max_c
        )
        log.cell_temp_avg_c = (
            Decimal(str(request.data['cell_temp_avg_c']))
            if request.data.get('cell_temp_avg_c')
            else log.cell_temp_avg_c
        )
        log.pack_temp_min_c = (
            Decimal(str(request.data['pack_temp_min_c']))
            if request.data.get('pack_temp_min_c')
            else log.pack_temp_min_c
        )
        log.pack_temp_max_c = (
            Decimal(str(request.data['pack_temp_max_c']))
            if request.data.get('pack_temp_max_c')
            else log.pack_temp_max_c
        )
        log.pack_temp_avg_c = (
            Decimal(str(request.data['pack_temp_avg_c']))
            if request.data.get('pack_temp_avg_c')
            else log.pack_temp_avg_c
        )
        log.internal_resistance_mohm = (
            Decimal(str(request.data['internal_resistance_mohm']))
            if request.data.get('internal_resistance_mohm')
            else log.internal_resistance_mohm
        )
        log.dc_resistance_mohm = (
            Decimal(str(request.data['dc_resistance_mohm']))
            if request.data.get('dc_resistance_mohm')
            else log.dc_resistance_mohm
        )
        log.measurement_type = request.data.get('measurement_type', log.measurement_type)
        log.source_device = request.data.get('source_device', log.source_device).strip()
        log.source_reference = request.data.get('source_reference', log.source_reference).strip()
        log.degradation_rate_pct_per_year = (
            Decimal(str(request.data['degradation_rate_pct_per_year']))
            if request.data.get('degradation_rate_pct_per_year')
            else log.degradation_rate_pct_per_year
        )
        log.projected_eol_date = request.data.get('projected_eol_date') or log.projected_eol_date
        log.notes = request.data.get('notes', log.notes).strip()
        log.save()

        return Response({'message': 'Battery health log updated successfully'})


# =============================================================================
# EV CHARGING COST APIs
# =============================================================================


class EVChargingCostListCreate(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        costs = EVChargingCost.objects.filter(tenant=request.tenant).select_related(
            'vehicle', 'charging_session', 'charging_station'
        )

        vehicle_id = request.query_params.get('vehicle_id')
        cost_type = request.query_params.get('cost_type')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if vehicle_id:
            costs = costs.filter(vehicle_id=vehicle_id)
        if cost_type:
            costs = costs.filter(cost_type=cost_type)
        if date_from:
            costs = costs.filter(cost_date__gte=date_from)
        if date_to:
            costs = costs.filter(cost_date__lte=date_to)

        costs = costs.order_by('-cost_date')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = costs.count()
        items = costs[start:end]

        results = []
        for c in items:
            results.append(
                {
                    'id': str(c.id),
                    'vehicle_id': str(c.vehicle_id),
                    'vehicle_reg': c.vehicle.registration_number if c.vehicle else None,
                    'cost_type': c.cost_type,
                    'cost_date': str(c.cost_date),
                    'cost_time': str(c.cost_time) if c.cost_time else None,
                    'energy_kwh': str(c.energy_kwh),
                    'rate_per_kwh': str(c.rate_per_kwh) if c.rate_per_kwh else None,
                    'rate_per_minute': str(c.rate_per_minute) if c.rate_per_minute else None,
                    'amount': str(c.total_cost),
                    'status': c.status,
                    'payment_mode': c.payment_mode,
                    'paid_at': c.paid_at.isoformat() if c.paid_at else None,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )


# =============================================================================
# EV ROUTE PLANNING APIs
# =============================================================================


class EVRoutePlanListCreate(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        plans = EVRoutePlan.objects.filter(tenant=request.tenant).select_related('vehicle', 'trip')

        vehicle_id = request.query_params.get('vehicle_id')
        status = request.query_params.get('status')

        if vehicle_id:
            plans = plans.filter(vehicle_id=vehicle_id)
        if status:
            plans = plans.filter(status=status)

        plans = plans.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = plans.count()
        items = plans[start:end]

        results = []
        for p in items:
            results.append(
                {
                    'id': str(p.id),
                    'vehicle_id': str(p.vehicle_id),
                    'vehicle_reg': p.vehicle.registration_number if p.vehicle else None,
                    'origin': p.origin,
                    'destination': p.destination,
                    'optimization_goal': p.optimization_goal,
                    'total_distance_km': str(p.total_distance_km),
                    'estimated_energy_kwh': str(p.estimated_energy_kwh),
                    'estimated_cost': str(p.estimated_cost),
                    'estimated_duration_minutes': p.estimated_duration_minutes,
                    'charging_stops': p.charging_stops,
                    'status': p.status,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create route plans.')

        vehicle_id = request.data.get('vehicle_id')
        if not vehicle_id:
            raise ValidationError({'vehicle_id': 'Vehicle is required.'})

        vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)

        plan = EVRoutePlan.objects.create(
            tenant=request.tenant,
            vehicle=vehicle,
            trip_id=request.data.get('trip_id') or None,
            origin=request.data.get('origin', '').strip(),
            destination=request.data.get('destination', '').strip(),
            origin_latitude=Decimal(request.data['origin_latitude']),
            origin_longitude=Decimal(request.data['origin_longitude']),
            destination_latitude=Decimal(request.data['destination_latitude']),
            destination_longitude=Decimal(request.data['destination_longitude']),
            waypoints=request.data.get('waypoints', []),
            optimization_goal=request.data.get('optimization_goal', 'BALANCED'),
            min_soc_buffer_pct=Decimal(str(request.data.get('min_soc_buffer_pct', '15'))),
            max_charging_stops=int(request.data.get('max_charging_stops', 3)),
            preferred_networks=request.data.get('preferred_networks', []),
            start_soc_pct=Decimal(str(request.data.get('start_soc_pct', '100'))),
            min_soc_pct=Decimal(str(request.data.get('min_soc_pct', '10'))),
            avoid_tolls=request.data.get('avoid_tolls', False),
            avoid_highways=request.data.get('avoid_highways', False),
            max_detour_km=int(request.data.get('max_detour_km', 0)),
            created_by=request.user,
        )

        # TODO: Implement actual route calculation with charging stops
        # This would integrate with a routing engine like OSRM/GraphHopper + charging station data

        return Response(
            {
                'id': str(plan.id),
                'message': 'Route plan created. Use POST /api/v1/fleet/ev/route-plans/<id>/calculate to calculate route.',
            },
            status=201,
        )


class EVRoutePlanDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, plan_id):
        plan = get_object_or_404(
            EVRoutePlan.objects.select_related('vehicle', 'trip').filter(tenant=request.tenant),
            id=plan_id,
        )
        return Response(
            {
                'id': str(plan.id),
                'vehicle_id': str(plan.vehicle_id),
                'vehicle_reg': plan.vehicle.registration_number if plan.vehicle else None,
                'origin': plan.origin,
                'destination': plan.destination,
                'optimization_goal': plan.optimization_goal,
                'total_distance_km': str(plan.total_distance_km),
                'estimated_energy_kwh': str(plan.estimated_energy_kwh),
                'estimated_cost': str(plan.estimated_cost),
                'estimated_duration_minutes': plan.estimated_duration_minutes,
                'charging_stops': plan.charging_stops,
                'status': plan.status,
                'start_soc_pct': str(plan.start_soc_pct),
                'min_soc_pct': str(plan.min_soc_pct),
                'created_at': plan.created_at.isoformat(),
            }
        )

    def post(self, request, plan_id):
        plan = get_object_or_404(EVRoutePlan.objects.filter(tenant=request.tenant), id=plan_id)

        action = request.data.get('action')
        if action == 'calculate':
            # TODO: Implement actual route calculation with OSRM/GraphHopper + charging stations
            plan.status = EVRoutePlan.Status.IN_PROGRESS
            plan.save(update_fields=['status', 'updated_at'])
            # TODO: Call routing engine
            plan.status = EVRoutePlan.Status.COMPLETED
            plan.total_distance_km = Decimal('500.00')
            plan.estimated_energy_kwh = Decimal('200.00')
            plan.estimated_cost = Decimal('15000.00')
            plan.estimated_duration_minutes = 480
            plan.charging_stops = [
                {
                    'station_id': 'station1',
                    'arrival_soc': '20',
                    'departure_soc': '80',
                    'duration_min': 45,
                    'cost': '500.00',
                }
            ]
            plan.estimated_energy_kwh = Decimal('200.00')
            plan.estimated_cost = Decimal('15000.00')
            plan.estimated_duration_minutes = 480
            plan.completed_at = timezone.now()
            plan.save(
                update_fields=[
                    'status',
                    'total_distance_km',
                    'estimated_energy_kwh',
                    'estimated_cost',
                    'estimated_duration_minutes',
                    'charging_stops',
                    'completed_at',
                    'updated_at',
                ]
            )

        elif action == 'start':
            plan.status = EVRoutePlan.Status.ACTIVE
            plan.started_at = timezone.now()
            plan.save(update_fields=['status', 'started_at', 'updated_at'])

        elif action == 'complete':
            plan.status = EVRoutePlan.Status.COMPLETED
            plan.completed_at = timezone.now()
            plan.actual_energy_kwh = Decimal(str(request.data.get('actual_energy_kwh', '0')))
            plan.actual_cost = Decimal(str(request.data.get('actual_cost', '0')))
            plan.actual_duration_minutes = int(request.data.get('actual_duration_minutes', 0))
            plan.save(
                update_fields=[
                    'status',
                    'completed_at',
                    'actual_energy_kwh',
                    'actual_cost',
                    'actual_duration_minutes',
                    'updated_at',
                ]
            )

        return Response({'message': f'Route plan {action}d successfully', 'status': plan.status})


# =============================================================================
# EV RANGE ESTIMATION APIs
# =============================================================================


class EVRangeEstimateListCreate(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        estimates = EVRangeEstimate.objects.filter(tenant=request.tenant).select_related('vehicle')

        vehicle_id = request.query_params.get('vehicle_id')
        method = request.query_params.get('method')

        if vehicle_id:
            estimates = estimates.filter(vehicle_id=vehicle_id)
        if method:
            estimates = estimates.filter(method=method)

        estimates = estimates.order_by('-estimated_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = estimates.count()
        items = estimates[start:end]

        results = []
        for e in items:
            results.append(
                {
                    'id': str(e.id),
                    'vehicle_id': str(e.vehicle_id),
                    'vehicle_reg': e.vehicle.registration_number if e.vehicle else None,
                    'estimated_at': e.estimated_at.isoformat(),
                    'estimated_range_km': str(e.range_km),
                    'confidence_pct': str(e.confidence_pct),
                    'method': e.method,
                    'current_soc_pct': str(e.current_soc_pct),
                    'energy_consumption_wh_per_km': str(e.energy_consumption_wh_per_km),
                    'usable_battery_kwh': str(e.usable_battery_kwh),
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE, Membership.Role.DRIVER}
        if role not in allowed:
            raise PermissionDenied('Only authorized users can create range estimates.')

        vehicle_id = request.data.get('vehicle_id')
        if not vehicle_id:
            raise ValidationError({'vehicle_id': 'Vehicle is required.'})

        vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)

        estimate = EVRangeEstimate.objects.create(
            tenant=request.tenant,
            vehicle=vehicle,
            range_km=Decimal(str(request.data.get('range_km', '0'))),
            confidence_pct=Decimal(str(request.data.get('confidence_pct', '80'))),
            method=request.data.get('method', 'ML_PREDICTION'),
            current_soc_pct=Decimal(str(request.data.get('current_soc_pct', '100'))),
            current_temp_c=Decimal(str(request.data['current_temp_c'])) if request.data.get('current_temp_c') else None,
            payload_weight_kg=Decimal(str(request.data['payload_weight_kg']))
            if request.data.get('payload_weight_kg')
            else None,
            elevation_gain_m=int(request.data.get('elevation_gain_m', '0')),
            avg_speed_kmh=Decimal(str(request.data['avg_speed_kmh'])) if request.data.get('avg_speed_kmh') else None,
            hvac_on=request.data.get('hvac_on', False),
            energy_consumption_wh_per_km=Decimal(str(request.data.get('energy_consumption_wh_per_km', '0'))),
            usable_battery_kwh=Decimal(str(request.data['usable_battery_kwh']))
            if request.data.get('usable_battery_kwh')
            else None,
            base_consumption=Decimal(str(request.data.get('base_consumption', '0'))),
            hvac_consumption=Decimal(str(request.data.get('hvac_consumption', '0'))),
            elevation_consumption=Decimal(str(request.data.get('elevation_consumption', '0'))),
            payload_consumption=Decimal(str(request.data.get('payload_consumption', '0'))),
            auxiliary_consumption=Decimal(str(request.data.get('auxiliary_consumption', '0'))),
        )

        return Response({'id': str(estimate.id), 'message': 'Range estimate created successfully'}, status=201)


class EVRangeEstimateDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, estimate_id):
        estimate = get_object_or_404(
            EVRangeEstimate.objects.select_related('vehicle').filter(tenant=request.tenant),
            id=estimate_id,
        )
        return Response(
            {
                'id': str(estimate.id),
                'vehicle_id': str(estimate.vehicle_id),
                'vehicle_reg': estimate.vehicle.registration_number if estimate.vehicle else None,
                'estimated_at': estimate.estimated_at.isoformat(),
                'range_km': str(estimate.range_km),
                'confidence_pct': str(estimate.confidence_pct),
                'method': estimate.method,
                'current_soc_pct': str(estimate.current_soc_pct),
                'current_temp_c': str(estimate.current_temp_c) if estimate.current_temp_c else None,
                'payload_weight_kg': str(estimate.payload_weight_kg) if estimate.payload_weight_kg else None,
                'elevation_gain_m': estimate.elevation_gain_m,
                'avg_speed_kmh': str(estimate.avg_speed_kmh) if estimate.avg_speed_kmh else None,
                'hvac_on': estimate.hvac_on,
                'energy_consumption_wh_per_km': str(estimate.energy_consumption_wh_per_km),
                'usable_battery_kwh': str(estimate.usable_battery_kwh),
                'base_consumption': str(estimate.base_consumption),
                'hvac_consumption': str(estimate.hvac_consumption),
                'elevation_consumption': str(estimate.elevation_consumption),
                'payload_consumption': str(estimate.payload_consumption),
                'auxiliary_consumption': str(estimate.auxiliary_consumption),
            }
        )


# =============================================================================
# EV FLEET DASHBOARD
# =============================================================================


class EVFleetDashboard(APIView):
    """GET /api/v1/fleet/ev/dashboard — EV fleet overview dashboard."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        # Vehicle stats
        vehicles = FleetVehicle.objects.filter(tenant=request.tenant)
        total_vehicles = vehicles.count()
        ev_vehicles = vehicles.filter(powertrain_type=FleetVehicle.PowertrainType.ELECTRIC).count()
        hybrid_vehicles = vehicles.filter(powertrain_type=FleetVehicle.PowertrainType.HYBRID).count()

        # Battery health
        evs = vehicles.filter(powertrain_type=FleetVehicle.PowertrainType.ELECTRIC)
        avg_health = FleetVehicle.objects.filter(
            tenant=request.tenant, powertrain_type=FleetVehicle.PowertrainType.ELECTRIC
        ).aggregate(avg=Avg('battery_health_pct'))['avg'] or Decimal('0.00')

        # Charging stats
        today = timezone.now().date()
        month_start = today.replace(day=1)

        sessions_this_month = EVChargingSession.objects.filter(
            tenant=request.tenant, session_start__date__gte=month_start
        )
        total_sessions = sessions_this_month.count()
        total_energy_kwh = sessions_this_month.aggregate(Sum('energy_delivered_kwh'))[
            'energy_delivered_kwh__sum'
        ] or Decimal('0.000')
        total_cost = sessions_this_month.aggregate(Sum('total_cost'))['total_cost__sum'] or Decimal('0.00')

        # Battery health
        battery_health_logs = EVBatteryHealthLog.objects.filter(
            tenant=request.tenant, measured_at__gte=timezone.now() - timezone.timedelta(days=30)
        )
        avg_soh = battery_health_logs.aggregate(avg=Avg('soh_pct'))['avg'] or Decimal('0.00')
        critical_batteries = FleetVehicle.objects.filter(
            tenant=request.tenant,
            powertrain_type=FleetVehicle.PowertrainType.ELECTRIC,
            battery_health_pct__lt=Decimal('70.00'),
        ).count()

        # Charging stations
        stations = EVChargingStation.objects.filter(tenant=request.tenant)
        active_stations = stations.filter(status=EVChargingStation.Status.ACTIVE).count()

        # Charging costs
        monthly_costs = EVChargingCost.objects.filter(
            tenant=request.tenant, cost_date__gte=month_start, cost_date__lte=today
        ).aggregate(total=Sum('total_cost'))['total'] or Decimal('0.00')

        return Response(
            {
                'fleet': {
                    'total_vehicles': total_vehicles,
                    'ev_vehicles': ev_vehicles,
                    'hybrid_vehicles': hybrid_vehicles,
                    'ev_percentage': str(
                        (ev_vehicles / total_vehicles * 100).quantize(Decimal('0.01'))
                        if total_vehicles > 0
                        else Decimal('0.00')
                    ),
                },
                'battery_health': {
                    'avg_soh_pct': str(avg_soh.quantize(Decimal('0.01'))),
                    'critical_batteries': critical_batteries,
                    'vehicles_needing_attention': FleetVehicle.objects.filter(
                        tenant=request.tenant,
                        powertrain_type=FleetVehicle.PowertrainType.ELECTRIC,
                        battery_health_pct__lt=Decimal('80.00'),
                    ).count(),
                },
                'charging': {
                    'sessions_this_month': total_sessions,
                    'energy_kwh': str(total_energy_kwh.quantize(Decimal('0.001'))),
                    'total_cost': str(total_cost.quantize(Decimal('0.01'))),
                    'avg_cost_per_kwh': str(
                        (total_cost / total_energy_kwh).quantize(Decimal('0.01'))
                        if total_energy_kwh > 0
                        else Decimal('0.00')
                    ),
                },
                'stations': {
                    'total': EVChargingStation.objects.filter(tenant=request.tenant).count(),
                    'active': EVChargingStation.objects.filter(
                        tenant=request.tenant, status=EVChargingStation.Status.ACTIVE
                    ).count(),
                },
                'battery_health': {
                    'avg_soh_pct': str(avg_soh.quantize(Decimal('0.01'))),
                    'critical_count': critical_batteries,
                },
            }
        )


# Add to imports
from rest_framework.views import APIView
