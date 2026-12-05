from decimal import Decimal

from django.db.models import Avg, F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from audit.models import AuditLog

from .models import (
    AIS140Alert,
    AIS140Certificate,
    AIS140ComplianceReport,
    AIS140Device,
    FleetVehicle,
)

# =============================================================================
# AIS-140 DEVICE APIs
# =============================================================================


class AIS140DeviceListCreate(APIView):
    """GET/POST /api/v1/fleet/ais140/devices — List and create AIS-140 devices."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        devices = AIS140Device.objects.filter(tenant=request.tenant).select_related('vehicle', 'certificate')

        status = request.query_params.get('status')
        vehicle_id = request.query_params.get('vehicle_id')
        certificate_expiring = request.query_params.get('certificate_expiring')

        if status:
            devices = devices.filter(status=status)
        if vehicle_id:
            devices = devices.filter(vehicle_id=vehicle_id)
        if certificate_expiring is not None and certificate_expiring.lower() == 'true':
            devices = devices.filter(certificate_expires_at__lte=timezone.localdate() + timezone.timedelta(days=30))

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
                    'device_imei': device.device_imei,
                    'device_type': device.device_type,
                    'vehicle_id': str(device.vehicle_id),
                    'vehicle_reg': device.vehicle.registration_number if device.vehicle_id else None,
                    'manufacturer': device.manufacturer,
                    'model': device.model,
                    'firmware_version': device.firmware_version,
                    'irnss_enabled': device.irnss_enabled,
                    'gps_enabled': device.gps_enabled,
                    'status': device.status,
                    'certificate_number': device.certificate_number,
                    'certificate_expires_at': str(device.certificate_expires_at)
                    if device.certificate_expires_at
                    else None,
                    'last_heartbeat_at': device.last_heartbeat_at.isoformat() if device.last_heartbeat_at else None,
                    'last_location_at': device.last_location_at.isoformat() if device.last_location_at else None,
                    'panic_button_enabled': device.panic_button_enabled,
                    'geo_fencing_enabled': device.geo_fencing_enabled,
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
            raise PermissionDenied('Only fleet managers or finance can register AIS-140 devices.')

        vehicle_id = request.data.get('vehicle_id')
        if not vehicle_id:
            raise ValidationError({'vehicle_id': 'Vehicle is required.'})

        vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)

        device = AIS140Device.objects.create(
            tenant=request.tenant,
            vehicle=vehicle,
            device_imei=request.data.get('device_imei', '').strip(),
            device_type=request.data.get('device_type', 'AIS140_IRNSS'),
            manufacturer=request.data.get('manufacturer', '').strip(),
            model=request.data.get('model', '').strip(),
            firmware_version=request.data.get('firmware_version', '').strip(),
            certificate_number=request.data.get('certificate_number', '').strip(),
            certificate_issued_at=request.data.get('certificate_issued_at') or None,
            certificate_expires_at=request.data.get('certificate_expires_at') or None,
            irnss_enabled=request.data.get('irnss_enabled', True),
            gps_enabled=request.data.get('gps_enabled', True),
            heartbeat_interval_seconds=int(request.data.get('heartbeat_interval_seconds', 60)),
            panic_button_enabled=request.data.get('panic_button_enabled', True),
            geo_fencing_enabled=request.data.get('geo_fencing_enabled', False),
            installed_at=request.data.get('installed_at') or None,
            installed_by=request.user,
            installation_notes=request.data.get('installation_notes', '').strip(),
            status=request.data.get('status', 'ACTIVE'),
            created_by=request.user,
        )

        # Create certificate record if certificate info provided
        if request.data.get('certificate_number'):
            AIS140Certificate.objects.create(
                tenant=request.tenant,
                device=device,
                certificate_number=device.certificate_number,
                issuing_authority=request.data.get('issuing_authority', '').strip(),
                issued_at=device.certificate_issued_at or timezone.localdate(),
                expires_at=device.certificate_expires_at or None,
                status=AIS140Certificate.Status.ACTIVE
                if device.certificate_expires_at and device.certificate_expires_at >= timezone.localdate()
                else AIS140Certificate.Status.PENDING,
                created_by=request.user,
            )

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='AIS140_DEVICE_REGISTERED',
            object_type='AIS140Device',
            object_id=str(device.id),
            metadata={'device_imei': device.device_imei, 'vehicle_reg': vehicle.registration_number},
        )

        return Response({'id': str(device.id), 'message': 'AIS-140 device registered successfully'}, status=201)


class AIS140DeviceDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/ais140/devices/<device_id> — Manage AIS-140 device."""

    permission_classes = [HasTenantMembership]

    def get(self, request, device_id):
        device = get_object_or_404(
            AIS140Device.objects.select_related('vehicle', 'certificate', 'created_by').filter(tenant=request.tenant),
            id=device_id,
        )
        return Response(
            {
                'id': str(device.id),
                'device_imei': device.device_imei,
                'device_type': device.device_type,
                'vehicle_id': str(device.vehicle_id),
                'vehicle_reg': device.vehicle.registration_number if device.vehicle_id else None,
                'manufacturer': device.manufacturer,
                'model': device.model,
                'firmware_version': device.firmware_version,
                'irnss_enabled': device.irnss_enabled,
                'gps_enabled': device.gps_enabled,
                'certificate_number': device.certificate_number,
                'certificate_issued_at': str(device.certificate_issued_at) if device.certificate_issued_at else None,
                'certificate_expires_at': str(device.certificate_expires_at) if device.certificate_expires_at else None,
                'status': device.status,
                'last_heartbeat_at': device.last_heartbeat_at.isoformat() if device.last_heartbeat_at else None,
                'last_location_at': device.last_location_at.isoformat() if device.last_location_at else None,
                'heartbeat_interval_seconds': device.heartbeat_interval_seconds,
                'panic_button_enabled': device.panic_button_enabled,
                'geo_fencing_enabled': device.geo_fencing_enabled,
                'installed_at': device.installed_at.isoformat() if device.installed_at else None,
                'installed_by': device.installed_by.email if device.installed_by else None,
                'certificate_document_id': str(device.certificate_document_id)
                if device.certificate_document_id
                else None,
            }
        )

    def put(self, request, device_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update AIS-140 devices.')

        device = get_object_or_404(AIS140Device.objects.filter(tenant=request.tenant), id=device_id)

        action = request.data.get('action')
        if action == 'update_certificate':
            device.certificate_number = request.data.get('certificate_number', device.certificate_number).strip()
            device.certificate_issued_at = request.data.get('certificate_issued_at') or device.certificate_issued_at
            device.certificate_expires_at = request.data.get('certificate_expires_at') or device.certificate_expires_at
            device.save(
                update_fields=['certificate_number', 'certificate_issued_at', 'certificate_expires_at', 'updated_at']
            )

            # Update certificate record
            cert, _ = AIS140Certificate.objects.get_or_create(tenant=request.tenant, device=device)
            cert.certificate_number = device.certificate_number
            cert.issued_at = device.certificate_issued_at
            cert.expires_at = device.certificate_expires_at
            cert.status = (
                AIS140Certificate.Status.ACTIVE
                if device.certificate_expires_at and device.certificate_expires_at >= timezone.localdate()
                else AIS140Certificate.Status.PENDING
            )
            cert.save()

        elif action == 'heartbeat':
            # Update heartbeat from device
            device.last_heartbeat_at = timezone.now()
            if request.data.get('latitude') and request.data.get('longitude'):
                device.last_location_at = timezone.now()
            device.save(update_fields=['last_heartbeat_at', 'last_location_at', 'updated_at'])

        elif action == 'update_status':
            device.status = request.data.get('status', device.status)
            device.save(update_fields=['status', 'updated_at'])

        else:
            # Regular update
            device.manufacturer = request.data.get('manufacturer', device.manufacturer).strip()
            device.model = request.data.get('model', device.model).strip()
            device.firmware_version = request.data.get('firmware_version', device.firmware_version).strip()
            device.irnss_enabled = request.data.get('irnss_enabled', device.irnss_enabled)
            device.gps_enabled = request.data.get('gps_enabled', device.gps_enabled)
            device.heartbeat_interval_seconds = int(
                request.data.get('heartbeat_interval_seconds', device.heartbeat_interval_seconds)
            )
            device.panic_button_enabled = request.data.get('panic_button_enabled', device.panic_button_enabled)
            device.geo_fencing_enabled = request.data.get('geo_fencing_enabled', device.geo_fencing_enabled)
            device.status = request.data.get('status', device.status)
            device.save()

        return Response({'message': 'AIS-140 device updated successfully'})

    def delete(self, request, device_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete AIS-140 devices.')

        device = get_object_or_404(AIS140Device.objects.filter(tenant=request.tenant), id=device_id)
        if device.status == AIS140Device.Status.ACTIVE:
            raise ValidationError({'error': 'Cannot delete active device. Set to inactive first.'})
        device.delete()
        return Response({'message': 'AIS-140 device deleted successfully'})


class AIS140DeviceHeartbeat(APIView):
    """POST /api/v1/fleet/ais140/devices/<device_id>/heartbeat — Receive device heartbeat."""

    permission_classes = [HasTenantMembership]

    def post(self, request, device_id):
        device = get_object_or_404(AIS140Device.objects.filter(tenant=request.tenant), id=device_id)

        device.last_heartbeat_at = timezone.now()
        if request.data.get('latitude') and request.data.get('longitude'):
            device.last_location_at = timezone.now()

        # Update status if was offline
        if device.status == AIS140Device.Status.INACTIVE:
            device.status = AIS140Device.Status.ACTIVE

        device.save(update_fields=['last_heartbeat_at', 'last_location_at', 'status', 'updated_at'])

        # Check for alerts
        self._check_alerts(device, request.data)

        return Response({'status': 'ok', 'heartbeat_received_at': device.last_heartbeat_at.isoformat()})

    def _check_alerts(self, device, data):
        """Check for alerts based on heartbeat data."""
        alerts = []

        # Check certificate expiry
        if device.certificate_expires_at and device.certificate_expires_at <= timezone.localdate() + timezone.timedelta(
            days=30
        ):
            alerts.append(
                {
                    'type': 'CERTIFICATE_EXPIRY',
                    'severity': 'HIGH'
                    if device.certificate_expires_at <= timezone.localdate() + timezone.timedelta(days=7)
                    else 'MEDIUM',
                }
            )

        # Check speed violation
        speed_kmh = data.get('speed_kmh')
        if speed_kmh and float(speed_kmh) > 80:  # Default speed limit
            alerts.append(
                {
                    'type': 'SPEED_VIOLATION',
                    'severity': 'HIGH',
                    'data': {'speed_kmh': speed_kmh},
                }
            )

        # Check GPS jamming (poor accuracy)
        accuracy = data.get('accuracy')
        if accuracy and float(accuracy) > 50:
            alerts.append(
                {
                    'type': 'GPS_JAMMING',
                    'severity': 'HIGH',
                    'data': {'accuracy': accuracy},
                }
            )

        # Create alerts
        for alert_data in alerts:
            AIS140Alert.objects.create(
                tenant=self.request.tenant,
                device=self.device,
                vehicle=self.device.vehicle,
                alert_type=alert_data['type'],
                severity=alert_data['severity'],
                title=alert_data['type'].replace('_', ' ').title(),
                description=f'Alert triggered for device {self.device.device_imei}',
                occurred_at=timezone.now(),
                speed_kmh=Decimal(str(data.get('speed_kmh', 0))) if data.get('speed_kmh') else None,
            )


# =============================================================================
# AIS-140 ALERT APIs
# =============================================================================


class AIS140AlertListCreate(APIView):
    """GET/POST /api/v1/fleet/ais140/alerts — List and create AIS-140 alerts."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        alerts = AIS140Alert.objects.filter(tenant=request.tenant).select_related(
            'device', 'vehicle', 'acknowledged_by', 'resolved_by', 'escalated_to'
        )

        device_id = request.query_params.get('device_id')
        vehicle_id = request.query_params.get('vehicle_id')
        alert_type = request.query_params.get('alert_type')
        severity = request.query_params.get('severity')
        status = request.query_params.get('status')

        if device_id:
            alerts = alerts.filter(device_id=device_id)
        if vehicle_id:
            alerts = alerts.filter(vehicle_id=vehicle_id)
        if alert_type:
            alerts = alerts.filter(alert_type=alert_type)
        if severity:
            alerts = alerts.filter(severity=severity)
        if status:
            alerts = alerts.filter(status=status)

        alerts = alerts.order_by('-occurred_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = alerts.count()
        items = alerts[start:end]

        results = []
        for alert in items:
            results.append(
                {
                    'id': str(alert.id),
                    'device_id': str(alert.device_id),
                    'device_imei': alert.device.device_imei,
                    'vehicle_id': str(alert.vehicle_id),
                    'vehicle_reg': alert.vehicle.registration_number if alert.vehicle_id else None,
                    'alert_type': alert.alert_type,
                    'severity': alert.severity,
                    'status': alert.status,
                    'title': alert.title,
                    'occurred_at': alert.occurred_at.isoformat(),
                    'latitude': str(alert.latitude) if alert.latitude else None,
                    'longitude': str(alert.longitude) if alert.longitude else None,
                    'speed_kmh': str(alert.speed_kmh) if alert.speed_kmh else None,
                    'acknowledged_by': alert.acknowledged_by.email if alert.acknowledged_by else None,
                    'acknowledged_at': alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
                    'resolved_by': alert.resolved_by.email if alert.resolved_by else None,
                    'resolved_at': alert.resolved_at.isoformat() if alert.resolved_at else None,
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
            raise PermissionDenied('Only fleet managers or finance can create alerts.')

        device_id = request.data.get('device_id')
        if not device_id:
            raise ValidationError({'device_id': 'Device is required.'})

        device = get_object_or_404(AIS140Device.objects.filter(tenant=request.tenant), id=device_id)

        alert = AIS140Alert.objects.create(
            tenant=request.tenant,
            device=device,
            vehicle=device.vehicle,
            alert_type=request.data.get('alert_type', 'OTHER'),
            severity=request.data.get('severity', 'MEDIUM'),
            title=request.data.get('title', '').strip(),
            description=request.data.get('description', '').strip(),
            occurred_at=request.data.get('occurred_at', timezone.now()),
            latitude=Decimal(str(request.data['latitude'])) if request.data.get('latitude') else None,
            longitude=Decimal(str(request.data['longitude'])) if request.data.get('longitude') else None,
            speed_kmh=Decimal(str(request.data['speed_kmh'])) if request.data.get('speed_kmh') else None,
            trip_id=request.data.get('trip_id') or None,
            raw_data=request.data.get('raw_data', {}),
        )

        return Response({'id': str(alert.id), 'message': 'Alert created successfully'}, status=201)


class AIS140AlertDetail(APIView):
    """GET/PUT /api/v1/fleet/ais140/alerts/<alert_id> — Manage AIS-140 alert."""

    permission_classes = [HasTenantMembership]

    def get(self, request, alert_id):
        alert = get_object_or_404(
            AIS140Alert.objects.select_related(
                'device', 'vehicle', 'acknowledged_by', 'resolved_by', 'escalated_to'
            ).filter(tenant=request.tenant),
            id=alert_id,
        )
        return Response(
            {
                'id': str(alert.id),
                'device_id': str(alert.device_id),
                'device_imei': alert.device.device_imei,
                'vehicle_id': str(alert.vehicle_id),
                'vehicle_reg': alert.vehicle.registration_number if alert.vehicle_id else None,
                'alert_type': alert.alert_type,
                'severity': alert.severity,
                'status': alert.status,
                'title': alert.title,
                'description': alert.description,
                'occurred_at': alert.occurred_at.isoformat(),
                'latitude': str(alert.latitude) if alert.latitude else None,
                'longitude': str(alert.longitude) if alert.longitude else None,
                'speed_kmh': str(alert.speed_kmh) if alert.speed_kmh else None,
                'heading_degrees': str(alert.heading_degrees) if alert.heading_degrees else None,
                'trip_id': str(alert.trip_id) if alert.trip_id else None,
                'speed_limit_kmh': str(alert.speed_limit_kmh) if alert.speed_limit_kmh else None,
                'acknowledged_by': alert.acknowledged_by.email if alert.acknowledged_by else None,
                'acknowledged_at': alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
                'resolved_by': alert.resolved_by.email if alert.resolved_by else None,
                'resolved_at': alert.resolved_at.isoformat() if alert.resolved_at else None,
                'resolution_notes': alert.resolution_notes,
                'resolution_action': alert.resolution_action,
                'escalated': alert.escalated,
                'escalated_at': alert.escalated_at.isoformat() if alert.escalated_at else None,
                'raw_data': alert.raw_data,
            }
        )

    def put(self, request, alert_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update alerts.')

        alert = get_object_or_404(AIS140Alert.objects.filter(tenant=request.tenant), id=alert_id)

        action = request.data.get('action')
        if action == 'acknowledge':
            if alert.status != AIS140Alert.Status.OPEN:
                raise ValidationError({'error': 'Only open alerts can be acknowledged.'})
            alert.status = AIS140Alert.Status.ACKNOWLEDGED
            alert.acknowledged_by = request.user
            alert.acknowledged_at = timezone.now()
            alert.save(update_fields=['status', 'acknowledged_by', 'acknowledged_at', 'updated_at'])

        elif action == 'resolve':
            if alert.status not in [
                AIS140Alert.Status.OPEN,
                AIS140Alert.Status.ACKNOWLEDGED,
                AIS140Alert.Status.INVESTIGATING,
            ]:
                raise ValidationError({'error': 'Alert must be open, acknowledged, or under investigation to resolve.'})
            alert.status = AIS140Alert.Status.RESOLVED
            alert.resolved_by = request.user
            alert.resolved_at = timezone.now()
            alert.resolution_notes = request.data.get('resolution_notes', '').strip()
            alert.resolution_action = request.data.get('resolution_action', '').strip()
            alert.save(
                update_fields=[
                    'status',
                    'resolved_by',
                    'resolved_at',
                    'resolution_notes',
                    'resolution_action',
                    'updated_at',
                ]
            )

        elif action == 'investigate':
            if alert.status not in [AIS140Alert.Status.OPEN, AIS140Alert.Status.ACKNOWLEDGED]:
                raise ValidationError({'error': 'Alert must be open or acknowledged to investigate.'})
            alert.status = AIS140Alert.Status.INVESTIGATING
            alert.save(update_fields=['status', 'updated_at'])

        elif action == 'escalate':
            escalated_to_id = request.data.get('escalated_to')
            if not escalated_to_id:
                raise ValidationError({'escalated_to': 'User ID is required for escalation.'})
            from accounts.models import User

            escalated_to = get_object_or_404(User, id=escalated_to_id)
            alert.escalated = True
            alert.escalated_at = timezone.now()
            alert.escalated_to = escalated_to
            alert.save(update_fields=['escalated', 'escalated_at', 'escalated_to', 'updated_at'])

        elif action == 'mark_false':
            alert.status = AIS140Alert.Status.FALSE_ALARM
            alert.resolved_by = request.user
            alert.resolved_at = timezone.now()
            alert.resolution_notes = request.data.get('resolution_notes', 'False alarm').strip()
            alert.resolution_action = 'FALSE_ALARM'
            alert.save(
                update_fields=[
                    'status',
                    'resolved_by',
                    'resolved_at',
                    'resolution_notes',
                    'resolution_action',
                    'updated_at',
                ]
            )

        return Response({'message': f'Alert {action}d successfully', 'status': alert.status})


# =============================================================================
# AIS-140 CERTIFICATE APIs
# =============================================================================


class AIS140CertificateListCreate(APIView):
    """GET/POST /api/v1/fleet/ais140/certificates — List and create certificates."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        certificates = AIS140Certificate.objects.filter(tenant=request.tenant).select_related(
            'device', 'device__vehicle'
        )

        status = request.query_params.get('status')
        device_id = request.query_params.get('device_id')
        expiring_soon = request.query_params.get('expiring_soon')

        if status:
            certificates = certificates.filter(status=status)
        if device_id:
            certificates = certificates.filter(device_id=device_id)
        if expiring_soon is not None and expiring_soon.lower() == 'true':
            certificates = certificates.filter(expires_at__lte=timezone.localdate() + timezone.timedelta(days=30))

        certificates = certificates.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = certificates.count()
        items = certificates[start:end]

        results = []
        for cert in items:
            results.append(
                {
                    'id': str(cert.id),
                    'certificate_number': cert.certificate_number,
                    'device_id': str(cert.device_id),
                    'device_imei': cert.device.device_imei,
                    'vehicle_reg': cert.device.vehicle.registration_number if cert.device.vehicle_id else None,
                    'issuing_authority': cert.issuing_authority,
                    'issued_at': str(cert.issued_at),
                    'expires_at': str(cert.expires_at),
                    'status': cert.status,
                    'device_imei': cert.device_imei,
                    'device_type': cert.device_type,
                    'firmware_version': cert.firmware_version,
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
            raise PermissionDenied('Only fleet managers or finance can create certificates.')

        device_id = request.data.get('device_id')
        if not device_id:
            raise ValidationError({'device_id': 'Device is required.'})

        device = get_object_or_404(AIS140Device.objects.filter(tenant=request.tenant), id=device_id)

        cert = AIS140Certificate.objects.create(
            tenant=request.tenant,
            device=device,
            certificate_number=request.data.get('certificate_number', '').strip(),
            issuing_authority=request.data.get('issuing_authority', '').strip(),
            issued_at=request.data.get('issued_at', timezone.localdate()),
            expires_at=request.data.get('expires_at') or None,
            device_imei=device.device_imei,
            device_type=device.device_type,
            firmware_version=request.data.get('firmware_version', '').strip(),
            insurer_quotation_ref=request.data.get('insurer_quotation_ref', '').strip(),
            quotation_date=request.data.get('quotation_date') or timezone.localdate(),
            quotation_valid_till=request.data.get('quotation_valid_till') or None,
            status=AIS140Certificate.Status.ACTIVE,
            created_by=request.user,
        )

        # Update device certificate info
        device.certificate_number = cert.certificate_number
        device.certificate_issued_at = cert.issued_at
        device.certificate_expires_at = cert.expires_at
        device.save(
            update_fields=['certificate_number', 'certificate_issued_at', 'certificate_expires_at', 'updated_at']
        )

        return Response(
            {
                'id': str(cert.id),
                'certificate_number': cert.certificate_number,
                'message': 'Certificate created successfully',
            },
            status=201,
        )


class AIS140CertificateDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/ais140/certificates/<cert_id> — Manage certificate."""

    permission_classes = [HasTenantMembership]

    def get(self, request, cert_id):
        cert = get_object_or_404(
            AIS140Certificate.objects.select_related('device', 'device__vehicle', 'signed_by', 'verified_by').filter(
                tenant=request.tenant
            ),
            id=cert_id,
        )
        return Response(
            {
                'id': str(cert.id),
                'certificate_number': cert.certificate_number,
                'device_id': str(cert.device_id),
                'device_imei': cert.device_imei,
                'device_type': cert.device_type,
                'issuing_authority': cert.issuing_authority,
                'issued_at': str(cert.issued_at),
                'expires_at': str(cert.expires_at) if cert.expires_at else None,
                'firmware_version': cert.firmware_version,
                'status': cert.status,
                'signed_by': cert.signed_by.email if cert.signed_by else None,
                'verified_by': cert.verified_by.email if cert.verified_by else None,
                'verified_at': cert.verified_at.isoformat() if cert.verified_at else None,
            }
        )

    def put(self, request, cert_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update certificates.')

        cert = get_object_or_404(AIS140Certificate.objects.filter(tenant=request.tenant), id=cert_id)

        action = request.data.get('action')
        if action == 'verify':
            cert.status = AIS140Certificate.Status.ACTIVE
            cert.verified_by = request.user
            cert.verified_at = timezone.now()
            cert.save(update_fields=['status', 'verified_by', 'verified_at', 'updated_at'])

        elif action == 'revoke':
            cert.status = AIS140Certificate.Status.REVOKED
            cert.save(update_fields=['status', 'updated_at'])

        elif action == 'renew':
            cert.expires_at = request.data.get('expires_at') or (timezone.localdate() + timezone.timedelta(days=365))
            cert.status = AIS140Certificate.Status.ACTIVE
            cert.renewal_initiated = True
            cert.renewal_initiated_at = timezone.now()
            cert.save(update_fields=['expires_at', 'status', 'renewal_initiated', 'renewal_initiated_at', 'updated_at'])

        return Response({'message': 'Certificate updated successfully'})

    def delete(self, request, cert_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete certificates.')

        cert = get_object_or_404(AIS140Certificate.objects.filter(tenant=request.tenant), id=cert_id)
        cert.delete()
        return Response({'message': 'Certificate deleted successfully'})


# =============================================================================
# AIS-140 COMPLIANCE REPORT APIs
# =============================================================================


class AIS140ComplianceReportListCreate(APIView):
    """GET/POST /api/v1/fleet/ais140/reports — List and create compliance reports."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        reports = AIS140ComplianceReport.objects.filter(tenant=request.tenant).select_related(
            'generated_by', 'submitted_by'
        )

        status = request.query_params.get('status')
        report_type = request.query_params.get('report_type')
        period_start = request.query_params.get('period_start')
        period_end = request.query_params.get('period_end')

        if status:
            reports = reports.filter(status=status)
        if report_type:
            reports = reports.filter(report_type=report_type)
        if period_start:
            reports = reports.filter(period_start__gte=period_start)
        if period_end:
            reports = reports.filter(period_end__lte=period_end)

        reports = reports.order_by('-created_at')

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
                    'report_type': r.report_type,
                    'financial_year': r.financial_year,
                    'period_start': str(r.period_start),
                    'period_end': str(r.period_end),
                    'total_devices': r.total_devices,
                    'active_devices': r.active_devices,
                    'non_compliant_devices': r.non_compliant_devices,
                    'total_alerts': r.total_alerts,
                    'critical_alerts': r.critical_alerts,
                    'emergency_events': r.emergency_events,
                    'compliance_percentage': str(r.compliance_percentage),
                    'is_compliant': r.is_compliant,
                    'status': r.status,
                    'generated_at': r.generated_at.isoformat(),
                    'submitted_at': r.submitted_at.isoformat() if r.submitted_at else None,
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
            raise PermissionDenied('Only fleet managers or finance can create compliance reports.')

        report = AIS140ComplianceReport.objects.create(
            tenant=request.tenant,
            report_number=f'AIS140-{timezone.now().strftime("%Y%m%d")}-{AIS140ComplianceReport.objects.filter(tenant=request.tenant).count() + 1:04d}',
            report_type=request.data.get('report_type', 'MONTHLY'),
            financial_year=request.data.get('financial_year', f'{timezone.now().year}-{timezone.now().year + 1}'[2:]),
            period_start=request.data.get('period_start'),
            period_end=request.data.get('period_end'),
            status=AIS140ComplianceReport.Status.DRAFT,
            generated_by=request.user,
        )

        return Response(
            {
                'id': str(report.id),
                'report_number': report.report_number,
                'message': 'Compliance report created successfully',
            },
            status=201,
        )


class AIS140ComplianceReportDetail(APIView):
    """GET/PUT /api/v1/fleet/ais140/reports/<report_id> — Manage compliance report."""

    permission_classes = [HasTenantMembership]

    def get(self, request, report_id):
        report = get_object_or_404(
            AIS140ComplianceReport.objects.select_related('generated_by', 'submitted_by').filter(tenant=request.tenant),
            id=report_id,
        )
        return Response(
            {
                'id': str(report.id),
                'report_number': report.report_number,
                'report_type': report.report_type,
                'financial_year': report.financial_year,
                'period_start': str(report.period_start),
                'period_end': str(report.period_end),
                'total_devices': report.total_devices,
                'active_devices': report.active_devices,
                'non_compliant_devices': report.non_compliant_devices,
                'total_alerts': report.total_alerts,
                'critical_alerts': report.critical_alerts,
                'emergency_events': report.emergency_events,
                'compliance_percentage': str(report.compliance_percentage),
                'is_compliant': report.is_compliant,
                'status': report.status,
                'generated_at': report.generated_at.isoformat(),
                'submitted_at': report.submitted_at.isoformat() if report.submitted_at else None,
                'acknowledgment_number': report.acknowledgment_number,
            }
        )

    def put(self, request, report_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update compliance reports.')

        report = get_object_or_404(AIS140ComplianceReport.objects.filter(tenant=request.tenant), id=report_id)

        action = request.data.get('action')
        if action == 'generate':
            if report.status != AIS140ComplianceReport.Status.DRAFT:
                raise ValidationError({'error': 'Only draft reports can be generated.'})

            # Generate report data
            self._generate_report_data(report)
            report.status = AIS140ComplianceReport.Status.GENERATED
            report.generated_at = timezone.now()
            report.generated_by = request.user
            report.save(update_fields=['status', 'generated_at', 'generated_by', 'updated_at'])

        elif action == 'submit':
            if report.status != AIS140ComplianceReport.Status.GENERATED:
                raise ValidationError({'error': 'Only generated reports can be submitted.'})
            report.status = AIS140ComplianceReport.Status.SUBMITTED
            report.submitted_at = timezone.now()
            report.submitted_by = request.user
            report.acknowledgment_number = request.data.get('acknowledgment_number', '').strip()
            report.submitted_to = request.data.get('submitted_to', '').strip()
            report.save(
                update_fields=[
                    'status',
                    'submitted_at',
                    'submitted_by',
                    'acknowledgment_number',
                    'submitted_to',
                    'updated_at',
                ]
            )

        elif action == 'accept':
            report.status = AIS140ComplianceReport.Status.ACCEPTED
            report.save(update_fields=['status', 'updated_at'])

        elif action == 'reject':
            report.status = AIS140ComplianceReport.Status.REJECTED
            report.save(update_fields=['status', 'updated_at'])

        return Response({'message': f'Report {action}d successfully', 'status': report.status})

    def _generate_report_data(self, report):
        """Generate report statistics."""
        from .models import AIS140Alert, AIS140Certificate, AIS140Device

        period_start = report.period_start
        period_end = report.period_end

        devices = AIS140Device.objects.filter(tenant=report.tenant)
        report.total_devices = devices.count()
        report.active_devices = devices.filter(status=AIS140Device.Status.ACTIVE).count()
        report.inactive_devices = devices.filter(status=AIS140Device.Status.INACTIVE).count()
        report.non_compliant_devices = devices.filter(status=AIS140Device.Status.NON_COMPLIANT).count()

        # Certificates
        certs = AIS140Certificate.objects.filter(tenant=report.tenant)
        report.valid_certificates = certs.filter(
            status=AIS140Certificate.Status.ACTIVE, expires_at__gte=timezone.localdate()
        ).count()
        report.expiring_certificates = certs.filter(
            status=AIS140Certificate.Status.ACTIVE, expires_at__lte=timezone.localdate() + timezone.timedelta(days=30)
        ).count()
        report.expired_certificates = certs.filter(status=AIS140Certificate.Status.EXPIRED).count()

        # Alerts
        alerts = AIS140Alert.objects.filter(
            tenant=report.tenant, occurred_at__date__gte=period_start, occurred_at__date__lte=period_end
        )
        report.total_alerts = alerts.count()
        report.critical_alerts = alerts.filter(severity=AIS140Alert.Severity.CRITICAL).count()
        report.high_alerts = alerts.filter(severity=AIS140Alert.Severity.HIGH).count()
        report.resolved_alerts = alerts.filter(status=AIS140Alert.Status.RESOLVED).count()
        report.open_alerts = alerts.filter(
            status__in=[AIS140Alert.Status.OPEN, AIS140Alert.Status.ACKNOWLEDGED, AIS140Alert.Status.INVESTIGATING]
        ).count()

        # Emergency
        emergency_alerts = alerts.filter(alert_type=AIS140Alert.AlertType.EMERGENCY)
        report.emergency_events = emergency_alerts.count()
        report.emergency_resolved = emergency_alerts.filter(status=AIS140Alert.Status.RESOLVED).count()

        # Response time
        resolved_alerts = alerts.filter(status=AIS140Alert.Status.RESOLVED, resolved_at__isnull=False)
        if resolved_alerts.exists():
            avg_response = resolved_alerts.aggregate(
                avg=Avg((F('resolved_at') - F('occurred_at')).total_seconds() / 60)
            )['avg']
            report.avg_response_time_minutes = (
                Decimal(str(avg_response)).quantize(Decimal('0.01')) if avg_response else None
            )

        # Compliance percentage
        total = report.total_devices
        if total > 0:
            report.compliance_percentage = Decimal(str((report.active_devices / total * 100).quantize(Decimal('0.01'))))
            report.compliance_percentage = (report.active_devices / total * 100).quantize(Decimal('0.01'))
            report.is_compliant = report.compliance_percentage >= Decimal('95.00')

        report.save(
            update_fields=[
                'total_devices',
                'active_devices',
                'inactive_devices',
                'non_compliant_devices',
                'valid_certificates',
                'expiring_certificates',
                'expired_certificates',
                'total_alerts',
                'critical_alerts',
                'high_alerts',
                'resolved_alerts',
                'open_alerts',
                'emergency_events',
                'emergency_resolved',
                'avg_response_time_minutes',
                'valid_certificates',
                'expiring_certificates',
                'expired_certificates',
                'compliance_percentage',
                'is_compliant',
                'updated_at',
            ]
        )


class AIS140Dashboard(APIView):
    """GET /api/v1/fleet/ais140/dashboard — AIS-140 compliance dashboard."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        # Device stats
        devices = AIS140Device.objects.filter(tenant=request.tenant)
        active_devices = devices.filter(status=AIS140Device.Status.ACTIVE).count()
        inactive_devices = devices.filter(status=AIS140Device.Status.INACTIVE).count()
        non_compliant = devices.filter(status=AIS140Device.Status.NON_COMPLIANT).count()
        cert_expiring = AIS140Certificate.objects.filter(
            tenant=request.tenant,
            status=AIS140Certificate.Status.ACTIVE,
            expires_at__lte=timezone.localdate() + timezone.timedelta(days=30),
        ).count()
        cert_expired = AIS140Certificate.objects.filter(
            tenant=request.tenant, status=AIS140Certificate.Status.EXPIRED
        ).count()

        # Alert stats
        alerts = AIS140Alert.objects.filter(tenant=request.tenant)
        open_alerts = alerts.filter(
            status__in=[AIS140Alert.Status.OPEN, AIS140Alert.Status.ACKNOWLEDGED, AIS140Alert.Status.INVESTIGATING]
        ).count()
        critical_alerts = alerts.filter(
            severity=AIS140Alert.Severity.CRITICAL,
            status__in=[AIS140Alert.Status.OPEN, AIS140Alert.Status.ACKNOWLEDGED, AIS140Alert.Status.INVESTIGATING],
        ).count()

        # Recent emergencies
        emergency_count = AIS140Alert.objects.filter(
            tenant=request.tenant,
            alert_type=AIS140Alert.AlertType.EMERGENCY,
            occurred_at__gte=timezone.now() - timezone.timedelta(days=7),
        ).count()

        # Certificate expiry
        expiring_30 = AIS140Certificate.objects.filter(
            tenant=request.tenant,
            status=AIS140Certificate.Status.ACTIVE,
            expires_at__lte=timezone.localdate() + timezone.timedelta(days=30),
        ).count()

        # Compliance score
        total_devices = AIS140Device.objects.filter(tenant=request.tenant).count()
        active = AIS140Device.objects.filter(tenant=request.tenant, status=AIS140Device.Status.ACTIVE).count()
        compliance_pct = (
            (active / total_devices * 100).quantize(Decimal('0.01')) if total_devices > 0 else Decimal('0.00')
        )

        return Response(
            {
                'devices': {
                    'total': AIS140Device.objects.filter(tenant=request.tenant).count(),
                    'active': active_devices,
                    'inactive': inactive_devices,
                    'non_compliant': non_compliant,
                },
                'certificates': {
                    'expiring_30d': cert_expiring,
                    'expired': cert_expired,
                },
                'alerts': {
                    'open': open_alerts,
                    'critical': critical_alerts,
                },
                'emergencies_7d': emergency_count,
                'certificates_expiring_30d': expiring_30,
                'compliance': {
                    'total_devices': AIS140Device.objects.filter(tenant=request.tenant).count(),
                    'active_devices': active_devices,
                    'compliance_percentage': str(compliance_pct),
                },
            }
        )
