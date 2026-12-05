from decimal import Decimal

from django.db.models import Avg, Max, Min
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership

from .models import (
    ColdChainComplianceReport,
    ColdChainDevice,
    ColdChainExcursion,
    ColdChainShipment,
    ColdChainTemperatureReading,
    FleetTrip,
)

# =============================================================================
# COLD CHAIN DEVICE APIs
# =============================================================================


class ColdChainDeviceListCreate(APIView):
    """GET/POST /api/v1/fleet/cold-chain/devices — List and create cold chain devices."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        devices = ColdChainDevice.objects.filter(tenant=request.tenant).select_related('vehicle')

        status = request.query_params.get('status')
        device_type = request.query_params.get('device_type')
        vehicle_id = request.query_params.get('vehicle_id')

        if status:
            devices = devices.filter(status=status)
        if device_type:
            devices = devices.filter(device_type=device_type)
        if vehicle_id:
            devices = devices.filter(vehicle_id=vehicle_id)

        devices = devices.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = devices.count()
        items = devices[start:end]

        results = []
        for device in items:
            results.append(
                {
                    'id': str(device.id),
                    'device_id': device.device_id,
                    'name': device.name,
                    'device_type': device.device_type,
                    'vehicle_id': str(device.vehicle_id) if device.vehicle_id else None,
                    'vehicle_reg': device.vehicle.registration_number if device.vehicle_id else None,
                    'container': device.container,
                    'temperature_range': f'{device.temperature_min}°C to {device.temperature_max}°C',
                    'humidity_range': f'{device.humidity_min}% to {device.humidity_max}%',
                    'accuracy': f'±{device.accuracy_temperature}°C, ±{device.accuracy_humidity}%',
                    'status': device.status,
                    'battery_level': str(device.battery_level) if device.battery_level else None,
                    'last_seen_at': device.last_seen_at.isoformat() if device.last_seen_at else None,
                    'sampling_interval_seconds': device.sampling_interval_seconds,
                    'calibration_due_at': device.calibration_due_at.isoformat() if device.calibration_due_at else None,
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
            raise PermissionDenied('Only fleet managers or finance can register cold chain devices.')

        device = ColdChainDevice.objects.create(
            tenant=request.tenant,
            device_id=request.data.get('device_id', '').strip(),
            name=request.data.get('name', '').strip(),
            device_type=request.data.get('device_type', 'GSM_GPS'),
            temperature_min=Decimal(str(request.data.get('temperature_min', '-40'))),
            temperature_max=Decimal(str(request.data.get('temperature_max', '85'))),
            humidity_min=Decimal(str(request.data.get('humidity_min', '0'))),
            humidity_max=Decimal(str(request.data.get('humidity_max', '100'))),
            accuracy_temperature=Decimal(str(request.data.get('accuracy_temperature', '0.5'))),
            accuracy_humidity=Decimal(str(request.data.get('accuracy_humidity', '3'))),
            vehicle_id=request.data.get('vehicle_id') or None,
            container=request.data.get('container', '').strip(),
            sampling_interval_seconds=int(request.data.get('sampling_interval_seconds', 300)),
            upload_interval_seconds=int(request.data.get('upload_interval_seconds', 900)),
            alert_recipients=request.data.get('alert_recipients', []),
            firmware_version=request.data.get('firmware_version', '').strip(),
            created_by=request.user,
        )

        return Response({'id': str(device.id), 'message': 'Cold chain device registered successfully'}, status=201)


class ColdChainDeviceDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/cold-chain/devices/<device_id> — Manage cold chain device."""

    permission_classes = [HasTenantMembership]

    def get(self, request, device_id):
        device = get_object_or_404(
            ColdChainDevice.objects.select_related('vehicle').filter(tenant=request.tenant),
            id=device_id,
        )
        return Response(
            {
                'id': str(device.id),
                'device_id': device.device_id,
                'name': device.name,
                'device_type': device.device_type,
                'vehicle_id': str(device.vehicle_id) if device.vehicle_id else None,
                'vehicle_reg': device.vehicle.registration_number if device.vehicle_id else None,
                'container': device.container,
                'temperature_min': str(device.temperature_min),
                'temperature_max': str(device.temperature_max),
                'humidity_min': str(device.humidity_min),
                'humidity_max': str(device.humidity_max),
                'accuracy_temperature': str(device.accuracy_temperature),
                'accuracy_humidity': str(device.accuracy_humidity),
                'last_calibrated_at': device.last_calibrated_at.isoformat() if device.last_calibrated_at else None,
                'calibration_due_at': device.calibration_due_at.isoformat() if device.calibration_due_at else None,
                'status': device.status,
                'battery_level': str(device.battery_level) if device.battery_level else None,
                'last_seen_at': device.last_seen_at.isoformat() if device.last_seen_at else None,
                'firmware_version': device.firmware_version,
                'sampling_interval_seconds': device.sampling_interval_seconds,
                'upload_interval_seconds': device.upload_interval_seconds,
                'alert_recipients': device.alert_recipients,
                'notes': device.notes,
            }
        )

    def put(self, request, device_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update cold chain devices.')

        device = get_object_or_404(ColdChainDevice.objects.filter(tenant=request.tenant), id=device_id)

        device.name = request.data.get('name', device.name).strip()
        device.device_type = request.data.get('device_type', device.device_type)
        device.temperature_min = Decimal(str(request.data.get('temperature_min', device.temperature_min)))
        device.temperature_max = Decimal(str(request.data.get('temperature_max', device.temperature_max)))
        device.humidity_min = Decimal(str(request.data.get('humidity_min', device.humidity_min)))
        device.humidity_max = Decimal(str(request.data.get('humidity_max', device.humidity_max)))
        device.accuracy_temperature = Decimal(
            str(request.data.get('accuracy_temperature', device.accuracy_temperature))
        )
        device.accuracy_humidity = Decimal(str(request.data.get('accuracy_humidity', device.accuracy_humidity)))
        device.vehicle_id = request.data.get('vehicle_id') or None
        device.container = request.data.get('container', device.container).strip()
        device.sampling_interval_seconds = int(
            request.data.get('sampling_interval_seconds', device.sampling_interval_seconds)
        )
        device.upload_interval_seconds = int(
            request.data.get('upload_interval_seconds', device.upload_interval_seconds)
        )
        device.alert_recipients = request.data.get('alert_recipients', device.alert_recipients)
        device.firmware_version = request.data.get('firmware_version', device.firmware_version).strip()
        device.notes = request.data.get('notes', device.notes)
        device.save()

        return Response({'message': 'Cold chain device updated successfully'})

    def delete(self, request, device_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete cold chain devices.')

        device = get_object_or_404(ColdChainDevice.objects.filter(tenant=request.tenant), id=device_id)
        if device.shipments.exists():
            raise ValidationError({'error': 'Cannot delete device with associated shipments. Deactivate instead.'})
        device.delete()
        return Response({'message': 'Cold chain device deleted successfully'})


class ColdChainDeviceCalibrate(APIView):
    """POST /api/v1/fleet/cold-chain/devices/<device_id>/calibrate — Record calibration."""

    permission_classes = [HasTenantMembership]

    def post(self, request, device_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can record calibration.')

        device = get_object_or_404(ColdChainDevice.objects.filter(tenant=request.tenant), id=device_id)

        device.last_calibrated_at = timezone.now()
        device.calibration_due_at = timezone.now() + timezone.timedelta(
            days=int(request.data.get('validity_days', 365))
        )
        if request.data.get('calibration_certificate_id'):
            from documents.models import Document

            cert = get_object_or_404(
                Document.objects.filter(tenant=request.tenant), id=request.data.get('calibration_certificate_id')
            )
            device.calibration_certificate = cert
        device.status = ColdChainDevice.Status.ACTIVE
        device.save(
            update_fields=[
                'last_calibrated_at',
                'calibration_due_at',
                'calibration_certificate',
                'status',
                'updated_at',
            ]
        )

        return Response(
            {
                'message': 'Calibration recorded successfully',
                'last_calibrated_at': device.last_calibrated_at.isoformat(),
                'calibration_due_at': device.calibration_due_at.isoformat(),
            }
        )


# =============================================================================
# COLD CHAIN SHIPMENT APIs
# =============================================================================


class ColdChainShipmentListCreate(APIView):
    """GET/POST /api/v1/fleet/cold-chain/shipments — List and create cold chain shipments."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        shipments = ColdChainShipment.objects.filter(tenant=request.tenant).select_related(
            'trip', 'device', 'compliance_report'
        )

        status = request.query_params.get('status')
        commodity_category = request.query_params.get('commodity_category')
        device_id = request.query_params.get('device_id')
        trip_id = request.query_params.get('trip_id')
        has_excursion = request.query_params.get('has_excursion')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if status:
            shipments = shipments.filter(status=status)
        if commodity_category:
            shipments = shipments.filter(commodity_category=commodity_category)
        if device_id:
            shipments = shipments.filter(device_id=device_id)
        if trip_id:
            shipments = shipments.filter(trip_id=trip_id)
        if has_excursion is not None:
            shipments = shipments.filter(has_excursion=has_excursion.lower() == 'true')
        if date_from:
            shipments = shipments.filter(created_at__date__gte=date_from)
        if date_to:
            shipments = shipments.filter(created_at__date__lte=date_to)

        shipments = shipments.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = shipments.count()
        items = shipments[start:end]

        results = []
        for s in items:
            results.append(
                {
                    'id': str(s.id),
                    'shipment_number': s.shipment_number,
                    'trip_id': str(s.trip_id) if s.trip_id else None,
                    'trip_number': s.trip.trip_number if s.trip_id else None,
                    'commodity_category': s.commodity_category,
                    'commodity_name': s.commodity_name,
                    'quantity': str(s.quantity),
                    'unit': s.unit,
                    'temp_range_required': f'{s.temp_min_required}°C to {s.temp_max_required}°C',
                    'humidity_range_required': f'{s.humidity_min_required}% to {s.humidity_max_required}%'
                    if s.humidity_min_required and s.humidity_max_required
                    else None,
                    'origin': s.origin,
                    'destination': s.destination,
                    'device_id': str(s.device_id) if s.device_id else None,
                    'device_name': s.device.name if s.device_id else None,
                    'status': s.status,
                    'loaded_at': s.loaded_at.isoformat() if s.loaded_at else None,
                    'departed_at': s.departed_at.isoformat() if s.departed_at else None,
                    'delivered_at': s.delivered_at.isoformat() if s.delivered_at else None,
                    'has_excursion': s.has_excursion,
                    'excursion_count': s.excursion_count,
                    'is_compliant': s.is_compliant,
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
            raise PermissionDenied('Only fleet managers or finance can create cold chain shipments.')

        trip_id = request.data.get('trip_id')
        trip = get_object_or_404(FleetTrip.objects.filter(tenant=request.tenant), id=trip_id) if trip_id else None

        device_id = request.data.get('device_id')
        if device_id:
            device = get_object_or_404(ColdChainDevice.objects.filter(tenant=request.tenant), id=device_id)
        else:
            device = None

        shipment = ColdChainShipment.objects.create(
            tenant=request.tenant,
            shipment_number=f'CC-{timezone.now().strftime("%Y%m%d")}-{ColdChainShipment.objects.filter(tenant=request.tenant).count() + 1:04d}',
            trip=trip,
            commodity_category=request.data.get('commodity_category', 'PHARMACEUTICAL'),
            commodity_name=request.data.get('commodity_name', '').strip(),
            commodity_description=request.data.get('commodity_description', '').strip(),
            batch_number=request.data.get('batch_number', '').strip(),
            lot_number=request.data.get('lot_number', '').strip(),
            quantity=Decimal(str(request.data.get('quantity', '0'))),
            unit=request.data.get('unit', 'kg').strip(),
            packaging_type=request.data.get('packaging_type', '').strip(),
            temp_min_required=Decimal(str(request.data.get('temp_min_required', '0'))),
            temp_max_required=Decimal(str(request.data.get('temp_max_required', '8'))),
            humidity_min_required=Decimal(str(request.data['humidity_min_required']))
            if request.data.get('humidity_min_required')
            else None,
            humidity_max_required=Decimal(str(request.data['humidity_max_required']))
            if request.data.get('humidity_max_required')
            else None,
            max_excursion_duration_minutes=int(request.data.get('max_excursion_duration_minutes', 30)),
            max_excursion_temp_deviation=Decimal(str(request.data.get('max_excursion_temp_deviation', '2'))),
            origin=request.data.get('origin', '').strip(),
            origin_latitude=Decimal(str(request.data['origin_latitude']))
            if request.data.get('origin_latitude')
            else None,
            origin_longitude=Decimal(str(request.data['origin_longitude']))
            if request.data.get('origin_longitude')
            else None,
            destination=request.data.get('destination', '').strip(),
            destination_latitude=Decimal(str(request.data['destination_latitude']))
            if request.data.get('destination_latitude')
            else None,
            destination_longitude=Decimal(str(request.data['destination_longitude']))
            if request.data.get('destination_longitude')
            else None,
            device=device,
            status=ColdChainShipment.Status.PLANNED,
            documents=request.data.get('documents', []),
            notes=request.data.get('notes', '').strip(),
            created_by=request.user,
        )

        # Link device if provided
        if device:
            device.status = ColdChainDevice.Status.ACTIVE
            device.save(update_fields=['status', 'updated_at'])

        return Response(
            {
                'id': str(shipment.id),
                'shipment_number': shipment.shipment_number,
                'message': 'Cold chain shipment created successfully',
            },
            status=201,
        )


class ColdChainShipmentDetail(APIView):
    """GET/PUT /api/v1/fleet/cold-chain/shipments/<shipment_id> — Manage cold chain shipment."""

    permission_classes = [HasTenantMembership]

    def get(self, request, shipment_id):
        shipment = get_object_or_404(
            ColdChainShipment.objects.select_related('trip', 'device', 'compliance_report').filter(
                tenant=request.tenant
            ),
            id=shipment_id,
        )
        return Response(
            {
                'id': str(shipment.id),
                'shipment_number': shipment.shipment_number,
                'trip_id': str(shipment.trip_id) if shipment.trip_id else None,
                'trip_number': shipment.trip.trip_number if shipment.trip_id else None,
                'commodity_category': shipment.commodity_category,
                'commodity_name': shipment.commodity_name,
                'commodity_description': shipment.commodity_description,
                'batch_number': shipment.batch_number,
                'lot_number': shipment.lot_number,
                'quantity': str(shipment.quantity),
                'unit': shipment.unit,
                'packaging_type': shipment.packaging_type,
                'temp_min_required': str(shipment.temp_min_required),
                'temp_max_required': str(shipment.temp_max_required),
                'humidity_min_required': str(shipment.humidity_min_required)
                if shipment.humidity_min_required
                else None,
                'humidity_max_required': str(shipment.humidity_max_required)
                if shipment.humidity_max_required
                else None,
                'max_excursion_duration_minutes': shipment.max_excursion_duration_minutes,
                'max_excursion_temp_deviation': str(shipment.max_excursion_temp_deviation),
                'origin': shipment.origin,
                'origin_latitude': str(shipment.origin_latitude) if shipment.origin_latitude else None,
                'origin_longitude': str(shipment.origin_longitude) if shipment.origin_longitude else None,
                'destination': shipment.destination,
                'destination_latitude': str(shipment.destination_latitude) if shipment.destination_latitude else None,
                'destination_longitude': str(shipment.destination_longitude)
                if shipment.destination_longitude
                else None,
                'device_id': str(shipment.device_id) if shipment.device_id else None,
                'device_name': shipment.device.name if shipment.device_id else None,
                'status': shipment.status,
                'loaded_at': shipment.loaded_at.isoformat() if shipment.loaded_at else None,
                'departed_at': shipment.departed_at.isoformat() if shipment.departed_at else None,
                'eta_at_destination': shipment.eta_at_destination.isoformat() if shipment.eta_at_destination else None,
                'delivered_at': shipment.delivered_at.isoformat() if shipment.delivered_at else None,
                'has_excursion': shipment.has_excursion,
                'excursion_count': shipment.excursion_count,
                'total_excursion_duration_minutes': shipment.total_excursion_duration_minutes,
                'max_temp_recorded': str(shipment.max_temp_recorded) if shipment.max_temp_recorded else None,
                'min_temp_recorded': str(shipment.min_temp_recorded) if shipment.min_temp_recorded else None,
                'is_compliant': shipment.is_compliant,
                'compliance_report_id': str(shipment.compliance_report_id) if shipment.compliance_report_id else None,
            }
        )

    def put(self, request, shipment_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update cold chain shipments.')

        shipment = get_object_or_404(ColdChainShipment.objects.filter(tenant=request.tenant), id=shipment_id)

        action = request.data.get('action')
        if action == 'load':
            if shipment.status != ColdChainShipment.Status.PLANNED:
                raise ValidationError({'error': 'Only planned shipments can be loaded.'})
            shipment.status = ColdChainShipment.Status.LOADED
            shipment.loaded_at = timezone.now()
            shipment.save(update_fields=['status', 'loaded_at', 'updated_at'])

        elif action == 'depart':
            if shipment.status != ColdChainShipment.Status.LOADED:
                raise ValidationError({'error': 'Only loaded shipments can depart.'})
            shipment.status = ColdChainShipment.Status.IN_TRANSIT
            shipment.departed_at = timezone.now()
            shipment.save(update_fields=['status', 'departed_at', 'updated_at'])

        elif action == 'arrive':
            if shipment.status != ColdChainShipment.Status.IN_TRANSIT:
                raise ValidationError({'error': 'Only in-transit shipments can arrive.'})
            shipment.status = ColdChainShipment.Status.ARRIVED
            shipment.save(update_fields=['status', 'updated_at'])

        elif action == 'deliver':
            if shipment.status != ColdChainShipment.Status.ARRIVED:
                raise ValidationError({'error': 'Only arrived shipments can be delivered.'})
            shipment.status = ColdChainShipment.Status.DELIVERED
            shipment.delivered_at = timezone.now()
            shipment.is_compliant = not shipment.has_excursion
            shipment.save(update_fields=['status', 'delivered_at', 'is_compliant', 'updated_at'])

            # Auto-generate compliance report
            self._generate_compliance_report(shipment, request.user)

        elif action == 'reject':
            if shipment.status not in [ColdChainShipment.Status.ARRIVED, ColdChainShipment.Status.DELIVERED]:
                raise ValidationError({'error': 'Only arrived/delivered shipments can be rejected.'})
            shipment.status = ColdChainShipment.Status.REJECTED
            shipment.save(update_fields=['status', 'updated_at'])

        else:
            # Regular update
            shipment.commodity_name = request.data.get('commodity_name', shipment.commodity_name).strip()
            shipment.commodity_description = request.data.get(
                'commodity_description', shipment.commodity_description
            ).strip()
            shipment.batch_number = request.data.get('batch_number', shipment.batch_number).strip()
            shipment.lot_number = request.data.get('lot_number', shipment.lot_number).strip()
            shipment.quantity = Decimal(str(request.data.get('quantity', shipment.quantity)))
            shipment.unit = request.data.get('unit', shipment.unit).strip()
            shipment.packaging_type = request.data.get('packaging_type', shipment.packaging_type).strip()
            shipment.temp_min_required = Decimal(str(request.data.get('temp_min_required', shipment.temp_min_required)))
            shipment.temp_max_required = Decimal(str(request.data.get('temp_max_required', shipment.temp_max_required)))
            shipment.origin = request.data.get('origin', shipment.origin).strip()
            shipment.destination = request.data.get('destination', shipment.destination).strip()
            shipment.notes = request.data.get('notes', shipment.notes)
            shipment.save()

        return Response({'message': f'Shipment {action} successful', 'status': shipment.status})

    def _generate_compliance_report(self, shipment, user):
        from .models import ColdChainComplianceReport, ColdChainTemperatureReading

        readings = ColdChainTemperatureReading.objects.filter(tenant=shipment.tenant, shipment=shipment)

        if not readings.exists():
            return None

        total = readings.count()
        compliant = readings.filter(is_excursion=False).count()
        excursion = readings.filter(is_excursion=True).count()

        temps = readings.aggregate(
            avg=Avg('temperature_celsius'),
            min=Min('temperature_celsius'),
            max=Max('temperature_celsius'),
        )

        report = ColdChainComplianceReport.objects.create(
            tenant=shipment.tenant,
            report_number=f'CCR-{timezone.now().strftime("%Y%m%d")}-{ColdChainComplianceReport.objects.filter(tenant=shipment.tenant).count() + 1:04d}',
            report_type=ColdChainComplianceReport.ReportType.DELIVERY,
            standard=ColdChainComplianceReport.Standard.GDP,
            shipment=shipment,
            period_start=shipment.departed_at or shipment.created_at,
            period_end=shipment.delivered_at or timezone.now(),
            total_readings=total,
            compliant_readings=compliant,
            excursion_readings=excursion,
            compliance_percentage=Decimal(str((compliant / total * 100).quantize(Decimal('0.01'))))
            if total > 0
            else Decimal('100.00'),
            avg_temperature=temps['avg'],
            min_temperature=temps['min'],
            max_temperature=temps['max'],
            total_excursions=shipment.excursion_count,
            total_excursion_duration_minutes=shipment.total_excursion_duration_minutes,
            max_excursion_deviation=shipment.max_excursion_temp_deviation,
            is_compliant=shipment.is_compliant,
            non_compliance_reasons=['Temperature excursion detected'] if shipment.has_excursion else [],
            generated_by=user,
        )

        shipment.compliance_report = report
        shipment.compliance_generated_at = timezone.now()
        shipment.save(update_fields=['compliance_report', 'compliance_generated_at', 'updated_at'])

        return report


# =============================================================================
# COLD CHAIN TEMPERATURE READING APIs
# =============================================================================


class ColdChainTemperatureReadingIngest(APIView):
    """POST /api/v1/fleet/cold-chain/readings/ingest — Ingest temperature readings from IoT devices."""

    permission_classes = [HasTenantMembership]

    def post(self, request):
        """Batch ingest temperature readings (for IoT device gateway)."""
        readings_data = request.data.get('readings', [])
        if not readings_data:
            raise ValidationError({'readings': 'At least one reading is required.'})

        created = 0
        errors = []
        excursions_to_create = []

        for idx, reading_data in enumerate(readings_data):
            try:
                device_id = reading_data.get('device_id')
                if not device_id:
                    errors.append(f'Reading {idx}: device_id required')
                    continue

                device = get_object_or_404(ColdChainDevice.objects.filter(tenant=request.tenant), id=device_id)

                # Find active shipment for this device
                shipment = ColdChainShipment.objects.filter(
                    tenant=request.tenant,
                    device=device,
                    status__in=[
                        ColdChainShipment.Status.LOADED,
                        ColdChainShipment.Status.IN_TRANSIT,
                        ColdChainShipment.Status.ARRIVED,
                    ],
                ).first()

                if not shipment:
                    # Create reading without shipment (device testing)
                    shipment = None

                temperature = Decimal(str(reading_data.get('temperature', '0')))
                humidity = Decimal(str(reading_data['humidity'])) if reading_data.get('humidity') else None

                # Check for excursion
                is_excursion = False
                excursion_type = ''
                if temperature > shipment.temp_max_required + shipment.max_excursion_temp_deviation:
                    is_excursion = True
                    excursion_type = 'TEMP_HIGH'
                elif temperature < shipment.temp_min_required - shipment.max_excursion_temp_deviation:
                    is_excursion = True
                    excursion_type = 'TEMP_LOW'
                elif humidity and shipment.humidity_max_required and humidity > shipment.humidity_max_required:
                    is_excursion = True
                    excursion_type = 'HUMIDITY_HIGH'
                elif humidity and shipment.humidity_min_required and humidity < shipment.humidity_min_required:
                    is_excursion = True
                    excursion_type = 'HUMIDITY_LOW'

                reading = ColdChainTemperatureReading.objects.create(
                    tenant=request.tenant,
                    shipment=shipment,
                    device=device,
                    temperature_celsius=temperature,
                    humidity_percent=Decimal(str(reading_data['humidity'])) if reading_data.get('humidity') else None,
                    latitude=Decimal(str(reading_data['latitude'])) if reading_data.get('latitude') else None,
                    longitude=Decimal(str(reading_data['longitude'])) if reading_data.get('longitude') else None,
                    altitude_meters=Decimal(str(reading_data['altitude'])) if reading_data.get('altitude') else None,
                    is_excursion=is_excursion,
                    excursion_type=excursion_type,
                    excursion_duration_minutes=int(reading_data.get('excursion_duration', 0)),
                    battery_level=Decimal(str(reading_data['battery_level']))
                    if reading_data.get('battery_level')
                    else None,
                    signal_strength=Decimal(str(reading_data['signal_strength']))
                    if reading_data.get('signal_strength')
                    else None,
                    recorded_at=reading_data.get('recorded_at', timezone.now()),
                )

                created += 1

                # Update device last seen
                device.last_seen_at = timezone.now()
                device.battery_level = (
                    Decimal(str(reading_data['battery_level']))
                    if reading_data.get('battery_level')
                    else device.battery_level
                )
                device.save(update_fields=['last_seen_at', 'battery_level', 'updated_at'])

                # Update shipment excursion tracking
                if shipment and is_excursion:
                    shipment.has_excursion = True
                    shipment.excursion_count += 1
                    if shipment.max_temp_recorded is None or temperature > shipment.max_temp_recorded:
                        shipment.max_temp_recorded = temperature
                    if shipment.min_temp_recorded is None or temperature < shipment.min_temp_recorded:
                        shipment.min_temp_recorded = temperature
                    shipment.save(
                        update_fields=[
                            'has_excursion',
                            'excursion_count',
                            'max_temp_recorded',
                            'min_temp_recorded',
                            'updated_at',
                        ]
                    )

                    # Create excursion record
                    excursions_to_create.append(
                        {
                            'shipment': shipment,
                            'device': device,
                            'reading': reading,
                            'temperature': temperature,
                            'excursion_type': excursion_type,
                        }
                    )

            except Exception as e:
                errors.append(f'Reading {idx}: {str(e)}')

        # Create excursion records
        for exc in excursions_to_create:
            self._create_excursion(exc['shipment'], exc['device'], exc['reading'], exc['excursion_type'])

        return Response(
            {
                'created': created,
                'errors': errors,
            },
            status=201 if created > 0 else 400,
        )

    def _create_excursion(self, shipment, device, reading, excursion_type):

        from .models import ColdChainExcursion

        # Determine severity
        temp_deviation = abs(
            reading.temperature_celsius - shipment.temp_max_required
            if excursion_type == 'TEMP_HIGH'
            else shipment.temp_min_required - reading.temperature_celsius
        )

        if temp_deviation > 5 or reading.excursion_duration_minutes > 60:
            severity = ColdChainExcursion.Severity.CRITICAL
        elif temp_deviation > 2 or reading.excursion_duration_minutes > 30:
            severity = ColdChainExcursion.Severity.MAJOR
        else:
            severity = ColdChainExcursion.Severity.MINOR

        excursion = ColdChainExcursion.objects.create(
            tenant=shipment.tenant,
            shipment=shipment,
            device=device,
            started_at=reading.recorded_at,
            temp_at_start=reading.temperature_celsius,
            max_temp_during=reading.temperature_celsius,
            min_temp_during=reading.temperature_celsius,
            temp_deviation_max=temp_deviation,
            humidity_at_start=reading.humidity_percent,
            max_humidity_during=reading.humidity_percent,
            min_humidity_during=reading.humidity_percent,
            severity=severity,
        )

        # Create alert
        # Alert logic would go here

        return excursion


class ColdChainTemperatureReadingList(APIView):
    """GET /api/v1/fleet/cold-chain/shipments/<shipment_id>/readings — List temperature readings for shipment."""

    permission_classes = [HasTenantMembership]

    def get(self, request, shipment_id):
        shipment = get_object_or_404(ColdChainShipment.objects.filter(tenant=request.tenant), id=shipment_id)

        readings = (
            ColdChainTemperatureReading.objects.filter(tenant=request.tenant, shipment=shipment)
            .select_related('device')
            .order_by('recorded_at')
        )

        is_excursion = request.query_params.get('is_excursion')
        if is_excursion is not None:
            readings = readings.filter(is_excursion=is_excursion.lower() == 'true')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 500)), 2000)
        start = (page - 1) * page_size
        end = start + page_size

        total = readings.count()
        items = readings[start:end]

        results = []
        for r in items:
            results.append(
                {
                    'id': str(r.id),
                    'temperature_celsius': str(r.temperature_celsius),
                    'humidity_percent': str(r.humidity_percent) if r.humidity_percent else None,
                    'is_excursion': r.is_excursion,
                    'excursion_type': r.excursion_type,
                    'excursion_duration_minutes': r.excursion_duration_minutes,
                    'latitude': str(r.latitude) if r.latitude else None,
                    'longitude': str(r.longitude) if r.longitude else None,
                    'battery_level': str(r.battery_level) if r.battery_level else None,
                    'signal_strength': str(r.signal_strength) if r.signal_strength else None,
                    'recorded_at': r.recorded_at.isoformat(),
                    'device_id': str(r.device_id),
                    'device_name': r.device.name,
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
# COLD CHAIN EXCURSION APIs
# =============================================================================


class ColdChainExcursionListCreate(APIView):
    """GET/POST /api/v1/fleet/cold-chain/excursions — List and create excursions."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        excursions = ColdChainExcursion.objects.filter(tenant=request.tenant).select_related(
            'shipment', 'device', 'resolved_by'
        )

        shipment_id = request.query_params.get('shipment_id')
        device_id = request.query_params.get('device_id')
        severity = request.query_params.get('severity')
        status = request.query_params.get('status')

        if shipment_id:
            excursions = excursions.filter(shipment_id=shipment_id)
        if device_id:
            excursions = excursions.filter(device_id=device_id)
        if severity:
            excursions = excursions.filter(severity=severity)
        if status:
            excursions = excursions.filter(status=status)

        excursions = excursions.order_by('-started_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = excursions.count()
        items = excursions[start:end]

        results = []
        for exc in items:
            results.append(
                {
                    'id': str(exc.id),
                    'shipment_id': str(exc.shipment_id),
                    'shipment_number': exc.shipment.shipment_number,
                    'device_id': str(exc.device_id),
                    'device_name': exc.device.name,
                    'started_at': exc.started_at.isoformat(),
                    'ended_at': exc.ended_at.isoformat() if exc.ended_at else None,
                    'duration_minutes': exc.duration_minutes,
                    'temp_at_start': str(exc.temp_at_start),
                    'max_temp_during': str(exc.max_temp_during),
                    'min_temp_during': str(exc.min_temp_during),
                    'temp_deviation_max': str(exc.temp_deviation_max),
                    'severity': exc.severity,
                    'status': exc.status,
                    'product_disposition': exc.product_disposition,
                    'root_cause_category': exc.root_cause_category,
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


class ColdChainExcursionDetail(APIView):
    """GET/PUT /api/v1/fleet/cold-chain/excursions/<excursion_id> — Manage excursion."""

    permission_classes = [HasTenantMembership]

    def get(self, request, excursion_id):
        excursion = get_object_or_404(
            ColdChainExcursion.objects.select_related('shipment', 'device', 'resolved_by').filter(
                tenant=request.tenant
            ),
            id=excursion_id,
        )
        return Response(
            {
                'id': str(excursion.id),
                'shipment_id': str(excursion.shipment_id),
                'shipment_number': excursion.shipment.shipment_number,
                'device_id': str(excursion.device_id),
                'device_name': excursion.device.name,
                'started_at': excursion.started_at.isoformat(),
                'ended_at': excursion.ended_at.isoformat() if excursion.ended_at else None,
                'duration_minutes': excursion.duration_minutes,
                'temp_at_start': str(excursion.temp_at_start),
                'temp_at_end': str(excursion.temp_at_end) if excursion.temp_at_end else None,
                'max_temp_during': str(excursion.max_temp_during),
                'min_temp_during': str(excursion.min_temp_during),
                'temp_deviation_max': str(excursion.temp_deviation_max),
                'humidity_at_start': str(excursion.humidity_at_start) if excursion.humidity_at_start else None,
                'max_humidity_during': str(excursion.max_humidity_during) if excursion.max_humidity_during else None,
                'min_humidity_during': str(excursion.min_humidity_during) if excursion.min_humidity_during else None,
                'severity': excursion.severity,
                'status': excursion.status,
                'affected_quantity': str(excursion.affected_quantity),
                'estimated_loss_value': str(excursion.estimated_loss_value),
                'product_disposition': excursion.product_disposition,
                'root_cause': excursion.root_cause,
                'root_cause_category': excursion.root_cause_category,
                'corrective_action': excursion.corrective_action,
                'preventive_action': excursion.preventive_action,
                'photos': excursion.photos,
                'documents': excursion.documents,
                'resolved_by': excursion.resolved_by.email if excursion.resolved_by else None,
                'resolved_at': excursion.resolved_at.isoformat() if excursion.resolved_at else None,
            }
        )

    def put(self, request, excursion_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update excursions.')

        excursion = get_object_or_404(ColdChainExcursion.objects.filter(tenant=request.tenant), id=excursion_id)

        action = request.data.get('action')
        if action == 'acknowledge':
            if excursion.status != ColdChainExcursion.Status.OPEN:
                raise ValidationError({'error': 'Only open excursions can be acknowledged.'})
            excursion.status = ColdChainExcursion.Status.ACKNOWLEDGED
            excursion.save(update_fields=['status', 'updated_at'])

        elif action == 'investigate':
            if excursion.status not in [ColdChainExcursion.Status.OPEN, ColdChainExcursion.Status.ACKNOWLEDGED]:
                raise ValidationError({'error': 'Excursion must be open or acknowledged.'})
            excursion.status = ColdChainExcursion.Status.INVESTIGATING
            excursion.root_cause = request.data.get('root_cause', '').strip()
            excursion.root_cause_category = request.data.get('root_cause_category', '').strip()
            excursion.save(update_fields=['status', 'root_cause', 'root_cause_category', 'updated_at'])

        elif action == 'resolve':
            if excursion.status not in [
                ColdChainExcursion.Status.OPEN,
                ColdChainExcursion.Status.ACKNOWLEDGED,
                ColdChainExcursion.Status.INVESTIGATING,
            ]:
                raise ValidationError({'error': 'Excursion must be under investigation to resolve.'})
            excursion.status = ColdChainExcursion.Status.RESOLVED
            excursion.ended_at = timezone.now()
            excursion.duration_minutes = int((excursion.ended_at - excursion.started_at).total_seconds() / 60)
            excursion.corrective_action = request.data.get('corrective_action', '').strip()
            excursion.preventive_action = request.data.get('preventive_action', '').strip()
            excursion.product_disposition = request.data.get('product_disposition', 'RELEASE')
            excursion.resolved_by = request.user
            excursion.resolved_at = timezone.now()
            excursion.save(
                update_fields=[
                    'status',
                    'ended_at',
                    'duration_minutes',
                    'corrective_action',
                    'preventive_action',
                    'product_disposition',
                    'resolved_by',
                    'resolved_at',
                    'updated_at',
                ]
            )

        elif action == 'quarantine':
            excursion.product_disposition = 'QUARANTINE'
            excursion.status = ColdChainExcursion.Status.PRODUCT_QUARANTINED
            excursion.save(update_fields=['product_disposition', 'status', 'updated_at'])

        elif action == 'reject':
            excursion.product_disposition = 'REJECT'
            excursion.status = ColdChainExcursion.Status.PRODUCT_REJECTED
            excursion.save(update_fields=['product_disposition', 'status', 'updated_at'])

        return Response({'message': f'Excursion {action} successful', 'status': excursion.status})


# =============================================================================
# COLD CHAIN COMPLIANCE REPORT APIs
# =============================================================================


class ColdChainComplianceReportListCreate(APIView):
    """GET/POST /api/v1/fleet/cold-chain/reports — List and create compliance reports."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        reports = ColdChainComplianceReport.objects.filter(tenant=request.tenant).select_related(
            'shipment', 'signed_by', 'generated_by'
        )

        shipment_id = request.query_params.get('shipment_id')
        report_type = request.query_params.get('report_type')
        standard = request.query_params.get('standard')
        is_compliant = request.query_params.get('is_compliant')

        if shipment_id:
            reports = reports.filter(shipment_id=shipment_id)
        if report_type:
            reports = reports.filter(report_type=report_type)
        if standard:
            reports = reports.filter(standard=standard)
        if is_compliant is not None:
            reports = reports.filter(is_compliant=is_compliant.lower() == 'true')

        reports = reports.order_by('-generated_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = reports.count()
        items = reports[start:end]

        results = []
        for r in items:
            results.append(
                {
                    'id': str(r.id),
                    'report_number': r.report_number,
                    'shipment_id': str(r.shipment_id),
                    'shipment_number': r.shipment.shipment_number,
                    'report_type': r.report_type,
                    'standard': r.standard,
                    'period_start': r.period_start.isoformat(),
                    'period_end': r.period_end.isoformat(),
                    'total_readings': r.total_readings,
                    'compliant_readings': r.compliant_readings,
                    'excursion_readings': r.excursion_readings,
                    'compliance_percentage': str(r.compliance_percentage),
                    'avg_temperature': str(r.avg_temperature) if r.avg_temperature else None,
                    'min_temperature': str(r.min_temperature) if r.min_temperature else None,
                    'max_temperature': str(r.max_temperature) if r.max_temperature else None,
                    'total_excursions': r.total_excursions,
                    'total_excursion_duration_minutes': r.total_excursion_duration_minutes,
                    'is_compliant': r.is_compliant,
                    'signed_by': r.signed_by.email if r.signed_by else None,
                    'signed_at': r.signed_at.isoformat() if r.signed_at else None,
                    'generated_by': r.generated_by.email if r.generated_by else None,
                    'generated_at': r.generated_at.isoformat(),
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


class ColdChainComplianceReportDetail(APIView):
    """GET/PUT /api/v1/fleet/cold-chain/reports/<report_id> — Manage compliance report."""

    permission_classes = [HasTenantMembership]

    def get(self, request, report_id):
        report = get_object_or_404(
            ColdChainComplianceReport.objects.select_related(
                'shipment', 'signed_by', 'generated_by', 'pdf_document'
            ).filter(tenant=request.tenant),
            id=report_id,
        )
        return Response(
            {
                'id': str(report.id),
                'report_number': report.report_number,
                'shipment_id': str(report.shipment_id),
                'shipment_number': report.shipment.shipment_number,
                'report_type': report.report_type,
                'standard': report.standard,
                'period_start': report.period_start.isoformat(),
                'period_end': report.period_end.isoformat(),
                'total_readings': report.total_readings,
                'compliant_readings': report.compliant_readings,
                'excursion_readings': report.excursion_readings,
                'compliance_percentage': str(report.compliance_percentage),
                'avg_temperature': str(report.avg_temperature) if report.avg_temperature else None,
                'min_temperature': str(report.min_temperature) if report.min_temperature else None,
                'max_temperature': str(report.max_temperature) if report.max_temperature else None,
                'avg_humidity': str(report.avg_humidity) if report.avg_humidity else None,
                'min_humidity': str(report.min_humidity) if report.min_humidity else None,
                'max_humidity': str(report.max_humidity) if report.max_humidity else None,
                'total_excursions': report.total_excursions,
                'total_excursion_duration_minutes': report.total_excursion_duration_minutes,
                'max_excursion_deviation': str(report.max_excursion_deviation)
                if report.max_excursion_deviation
                else None,
                'is_compliant': report.is_compliant,
                'non_compliance_reasons': report.non_compliance_reasons,
                'signed_by': report.signed_by.email if report.signed_by else None,
                'signed_at': report.signed_at.isoformat() if report.signed_at else None,
                'pdf_document_id': str(report.pdf_document_id) if report.pdf_document_id else None,
            }
        )

    def put(self, request, report_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update reports.')

        report = get_object_or_404(ColdChainComplianceReport.objects.filter(tenant=request.tenant), id=report_id)

        action = request.data.get('action')
        if action == 'sign':
            if report.signed_by:
                raise ValidationError({'error': 'Report already signed.'})
            report.signed_by = request.user
            report.signed_at = timezone.now()
            # Generate signature hash
            import hashlib

            data = f'{report.report_number}{report.shipment_id}{report.generated_at.isoformat()}{request.user.id}'
            report.signature_hash = hashlib.sha256(data.encode()).hexdigest()
            report.save(update_fields=['signed_by', 'signed_at', 'signature_hash', 'updated_at'])

        return Response({'message': 'Report signed successfully'})


# =============================================================================
# COLD CHAIN DASHBOARD
# =============================================================================


class ColdChainDashboard(APIView):
    """GET /api/v1/fleet/cold-chain/dashboard — Cold chain monitoring dashboard."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        # Device stats
        devices = ColdChainDevice.objects.filter(tenant=request.tenant)
        active_devices = devices.filter(status=ColdChainDevice.Status.ACTIVE)
        low_battery_devices = devices.filter(status=ColdChainDevice.Status.LOW_BATTERY)
        calibration_due = devices.filter(calibration_due_at__lte=timezone.now() + timezone.timedelta(days=30))

        # Shipment stats
        shipments = ColdChainShipment.objects.filter(tenant=request.tenant)
        in_transit = shipments.filter(status=ColdChainShipment.Status.IN_TRANSIT)
        with_excursion = shipments.filter(has_excursion=True)
        delivered = shipments.filter(status=ColdChainShipment.Status.DELIVERED)
        rejected = shipments.filter(status=ColdChainShipment.Status.REJECTED)

        # Excursion stats
        excursions = ColdChainExcursion.objects.filter(tenant=request.tenant)
        open_excursions = excursions.filter(
            status__in=[
                ColdChainExcursion.Status.OPEN,
                ColdChainExcursion.Status.ACKNOWLEDGED,
                ColdChainExcursion.Status.INVESTIGATING,
            ]
        )
        critical_excursions = open_excursions.filter(severity=ColdChainExcursion.Severity.CRITICAL)

        # Compliance
        reports = ColdChainComplianceReport.objects.filter(tenant=request.tenant)
        compliant_shipments = reports.filter(is_compliant=True).count()
        non_compliant_shipments = reports.filter(is_compliant=False).count()

        # Temperature readings (last 24h)
        recent_readings = ColdChainTemperatureReading.objects.filter(
            tenant=request.tenant, recorded_at__gte=timezone.now() - timezone.timedelta(hours=24)
        )
        excursion_readings = recent_readings.filter(is_excursion=True).count()

        return Response(
            {
                'devices': {
                    'total': devices.count(),
                    'active': active_devices.count(),
                    'low_battery': low_battery_devices.count(),
                    'calibration_due_30d': calibration_due.count(),
                },
                'shipments': {
                    'total': shipments.count(),
                    'in_transit': in_transit.count(),
                    'with_excursion': with_excursion.count(),
                    'delivered': delivered.count(),
                    'rejected': rejected.count(),
                },
                'excursions': {
                    'total': excursions.count(),
                    'open': open_excursions.count(),
                    'critical': critical_excursions.count(),
                },
                'compliance': {
                    'compliant': compliant_shipments,
                    'non_compliant': non_compliant_shipments,
                    'compliance_rate': str(
                        (compliant_shipments / max(1, compliant_shipments + non_compliant_shipments) * 100).quantize(
                            Decimal('0.01')
                        )
                    ),
                },
                'readings_24h': {
                    'total': recent_readings.count(),
                    'excursions': excursion_readings,
                },
            }
        )
