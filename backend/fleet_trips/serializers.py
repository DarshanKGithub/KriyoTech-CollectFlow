from django.db.models import Q
from rest_framework import serializers

from fleet_drivers.models import FleetDriverSchedule
from fleet_tracking.models import FleetTripLocation, FleetTripLocationSample

from .models import (
    FleetDispatchPlan,
    FleetDispatchRouteAttempt,
    FleetResourceReservation,
    FleetTrip,
    FleetTripManifestItem,
    FleetTripReschedule,
    FleetTripStop,
    ReturnLoadOffer,
    ShipmentAccessLink,
    ShipmentNotice,
)

# Import related models using string references to avoid circular imports
# These will be resolved at runtime
FleetVehicle = 'fleet_vehicles.FleetVehicle'
FleetDriver = 'fleet_drivers.FleetDriver'
TransportOrder = 'fleet_billing.TransportOrder'
Document = 'documents.Document'
User = 'accounts.User'
TripRevenueLine = 'fleet_billing.TripRevenueLine'
TripExpenseLine = 'fleet_billing.TripExpenseLine'
DriverTripEarning = 'fleet_drivers.DriverTripEarning'
TripDeliveryProof = 'fleet_billing.TripDeliveryProof'


class FleetTripStopSerializer(serializers.ModelSerializer):
    order_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    order = serializers.SerializerMethodField()

    class Meta:
        model = FleetTripStop
        fields = [
            'id',
            'sequence',
            'order_id',
            'order',
            'kind',
            'address',
            'latitude',
            'longitude',
            'window_start',
            'window_end',
            'service_minutes',
            'planned_at',
            'actual_at',
            'status',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_order(self, obj):
        if obj.order_id:
            return {'id': str(obj.order_id), 'order_number': obj.order.order_number}
        return None


class FleetTripManifestItemSerializer(serializers.ModelSerializer):
    order_id = serializers.UUIDField(write_only=True)
    order = serializers.SerializerMethodField()

    class Meta:
        model = FleetTripManifestItem
        fields = ['id', 'order_id', 'order', 'quantity', 'load_unit', 'status', 'created_at']
        read_only_fields = ['id', 'created_at']

    def get_order(self, obj):
        return {'id': str(obj.order_id), 'order_number': obj.order.order_number}


class FleetTripSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    driver_id = serializers.UUIDField(write_only=True)
    transport_order_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()
    driver = serializers.SerializerMethodField()
    transport_order = serializers.SerializerMethodField()
    manifest_items = FleetTripManifestItemSerializer(many=True, read_only=True)
    stops = FleetTripStopSerializer(many=True, read_only=True)
    delivery_proof_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    delivery_proof_name = serializers.CharField(source='delivery_proof.filename', read_only=True, default=None)
    pod_available = serializers.BooleanField(read_only=True, default=False)
    delivery_exception = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = FleetTrip
        fields = [
            'id',
            'trip_number',
            'vehicle_id',
            'driver_id',
            'transport_order_id',
            'vehicle',
            'driver',
            'transport_order',
            'manifest_items',
            'stops',
            'pod_available',
            'delivery_exception',
            'customer_reference',
            'origin',
            'destination',
            'load_state',
            'starts_at',
            'ends_at',
            'pickup_at',
            'loaded_at',
            'delivery_at',
            'predicted_arrival_at',
            'eta_source',
            'delay_reason',
            'odometer_start',
            'odometer_end',
            'delivery_proof_id',
            'delivery_proof_name',
            'delivery_signature_name',
            'status',
            'review_note',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'status',
            'review_note',
            'pickup_at',
            'loaded_at',
            'delivery_at',
            'predicted_arrival_at',
            'eta_source',
            'delivery_proof_name',
            'created_at',
            'updated_at',
        ]

    def get_vehicle(self, obj):
        return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}

    def get_transport_order(self, obj):
        try:
            order = obj.transport_order
        except TransportOrder.DoesNotExist:
            return None
        if order is None:
            return None
        return {'id': str(order.id), 'order_number': order.order_number, 'customer_name': order.customer.name}

    def validate(self, attrs):
        from fleet.compatibility import load_compatibility
        from fleet.models import FleetDriver, FleetVehicle, TransportOrder

        tenant = self.context['tenant']
        vehicle_id = attrs.pop('vehicle_id', getattr(self.instance, 'vehicle_id', None))
        driver_id = attrs.pop('driver_id', getattr(self.instance, 'driver_id', None))

        vehicle = FleetVehicle.objects.filter(tenant=tenant, id=vehicle_id, status=FleetVehicle.Status.ACTIVE).first()
        driver = FleetDriver.objects.filter(tenant=tenant, id=driver_id, status=FleetDriver.Status.ACTIVE).first()

        if vehicle is None:
            raise serializers.ValidationError({'vehicle_id': 'Choose an active truck in this workspace.'})
        if driver is None:
            raise serializers.ValidationError({'driver_id': 'Choose an active driver in this workspace.'})

        odometer_start = attrs.get('odometer_start', getattr(self.instance, 'odometer_start', None))
        odometer_end = attrs.get('odometer_end', getattr(self.instance, 'odometer_end', None))
        if odometer_start is not None and odometer_end is not None and odometer_end < odometer_start:
            raise serializers.ValidationError(
                {'odometer_end': 'Ending odometer cannot be less than starting odometer.'}
            )

        starts_at = attrs.get('starts_at', getattr(self.instance, 'starts_at', None))
        ends_at = attrs.get('ends_at', getattr(self.instance, 'ends_at', None))
        if starts_at and ends_at and ends_at <= starts_at:
            raise serializers.ValidationError({'ends_at': 'Trip end time must be after its start time.'})

        if starts_at and ends_at:
            overlaps = FleetTrip.objects.filter(
                tenant=tenant,
                status__in=[
                    FleetTrip.Status.IN_PROGRESS,
                    FleetTrip.Status.COMPLETED,
                    FleetTrip.Status.SUBMITTED,
                    FleetTrip.Status.APPROVED,
                ],
                starts_at__lt=ends_at,
                ends_at__gt=starts_at,
            ).filter(Q(vehicle=vehicle) | Q(driver=driver))
            if self.instance:
                overlaps = overlaps.exclude(id=self.instance.id)
            if overlaps.exists():
                raise serializers.ValidationError('The selected truck or driver has an overlapping trip.')

        attrs['vehicle'], attrs['driver'] = vehicle, driver
        order_id = attrs.pop('transport_order_id', getattr(self.instance, 'transport_order_id', None))
        current_order_id = getattr(self.instance, 'transport_order_id', None)

        if self.instance and order_id != current_order_id:
            raise serializers.ValidationError(
                {'transport_order_id': "A trip's transport order cannot be changed after the trip is created."}
            )

        if order_id is not None:
            order = TransportOrder.objects.filter(tenant=tenant, id=order_id).select_related('customer').first()
            if order is None:
                raise serializers.ValidationError(
                    {'transport_order_id': 'Transport order not found in this workspace.'}
                )
            if (
                order.status in {TransportOrder.Status.CANCELLED, TransportOrder.Status.DELIVERED}
                and order_id != current_order_id
            ):
                raise serializers.ValidationError({'transport_order_id': 'Choose an open transport order.'})
            linked_trip = (
                FleetTrip.objects.filter(transport_order=order).exclude(id=getattr(self.instance, 'id', None)).first()
            )
            if linked_trip:
                raise serializers.ValidationError(
                    {'transport_order_id': 'This transport order is already linked to a trip.'}
                )
            fit, reason = load_compatibility(vehicle, order)
            if fit is False:
                raise serializers.ValidationError({'transport_order_id': reason})

        return attrs


class FleetDriverScheduleSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    driver = serializers.SerializerMethodField()

    class Meta:
        model = FleetDriverSchedule
        fields = ['id', 'driver_id', 'driver', 'kind', 'starts_at', 'ends_at', 'note', 'active', 'created_at']
        read_only_fields = ['id', 'created_at']

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}


class FleetResourceReservationSerializer(serializers.ModelSerializer):
    class Meta:
        model = FleetResourceReservation
        fields = ['id', 'trip', 'vehicle', 'driver', 'starts_at', 'ends_at', 'released_at', 'created_at']
        read_only_fields = ['id', 'created_at']


class FleetDispatchPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = FleetDispatchPlan
        fields = [
            'id',
            'request_key',
            'input_fingerprint',
            'status',
            'snapshot',
            'selected_option',
            'starts_at',
            'expires_at',
            'confirmed_trip',
            'created_by',
            'confirmed_by',
            'confirmed_at',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class FleetDispatchRouteAttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = FleetDispatchRouteAttempt
        fields = [
            'id',
            'plan',
            'assignment_index',
            'status',
            'requested_at',
            'completed_at',
            'response_code',
            'duration_ms',
            'distance_m',
            'duration_seconds',
            'error_code',
        ]
        read_only_fields = ['id']


class ReturnLoadOfferSerializer(serializers.ModelSerializer):
    source_trip_id = serializers.UUIDField(write_only=True)
    order_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = ReturnLoadOffer
        fields = [
            'id',
            'source_trip_id',
            'order_id',
            'trip_id',
            'status',
            'proposed_amount',
            'accepted_amount',
            'notes',
            'offered_by',
            'accepted_by',
            'accepted_at',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'offered_by', 'accepted_by', 'accepted_at', 'created_at', 'updated_at']


class ShipmentAccessLinkSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = ShipmentAccessLink
        fields = [
            'id',
            'trip_id',
            'token_hash',
            'notify_email',
            'notify_phone',
            'consent_note',
            'expires_at',
            'revoked_at',
            'created_by',
            'created_at',
        ]
        read_only_fields = ['id', 'token_hash', 'created_at']


class ShipmentNoticeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShipmentNotice
        fields = [
            'id',
            'link',
            'event_key',
            'delivery_key',
            'channel',
            'payload',
            'status',
            'attempts',
            'next_attempt_at',
            'last_error',
            'provider_reference',
            'updated_at',
            'created_at',
        ]
        read_only_fields = ['id', 'delivery_key', 'updated_at', 'created_at']


class FleetTripLocationSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    reported_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetTripLocation
        fields = [
            'id',
            'trip_id',
            'reported_by_id',
            'source_provider',
            'latitude',
            'longitude',
            'accuracy_m',
            'speed_kmh',
            'heading_degrees',
            'ignition_on',
            'captured_at',
            'received_at',
            'client_event_id',
        ]
        read_only_fields = ['id', 'received_at']


class FleetTripLocationSampleSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    reported_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetTripLocationSample
        fields = [
            'id',
            'trip_id',
            'reported_by_id',
            'source_provider',
            'latitude',
            'longitude',
            'accuracy_m',
            'speed_kmh',
            'heading_degrees',
            'ignition_on',
            'captured_at',
            'received_at',
            'client_event_id',
        ]
        read_only_fields = ['id', 'received_at']


class FleetTripRescheduleSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetTripReschedule
        fields = [
            'id',
            'trip_id',
            'branch_id',
            'reason',
            'status',
            'original_start',
            'original_end',
            'new_start',
            'new_end',
            'delay_hours',
            'cost_impact',
            'requested_by',
            'requested_at',
            'approved_by',
            'approved_at',
            'rejection_reason',
            'customer_notified',
            'customer_notified_at',
            'notes',
        ]
        read_only_fields = ['id', 'requested_by', 'requested_at', 'approved_by', 'approved_at']
