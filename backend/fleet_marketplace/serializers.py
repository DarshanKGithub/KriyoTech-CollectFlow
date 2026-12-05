from django.apps import apps
from rest_framework import serializers

from .models import (
    FreightLoad,
    LoadBid,
    LoadContract,
    LoadPayment,
    LoadReview,
    MarketplaceDispute,
    Shipper,
    Transporter,
)

User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')


class ShipperSerializer(serializers.ModelSerializer):
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    verified_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by = serializers.SerializerMethodField()

    class Meta:
        model = Shipper
        fields = [
            'id',
            'name',
            'contact_person',
            'phone',
            'email',
            'gstin',
            'pan_number',
            'address',
            'city',
            'state',
            'pincode',
            'bank_account_number',
            'bank_ifsc',
            'bank_name',
            'account_holder_name',
            'status',
            'is_verified',
            'verified_at',
            'verified_by_id',
            'kyc_documents',
            'total_loads_posted',
            'total_loads_matched',
            'total_freight_value',
            'average_rating',
            'on_time_payment_rate',
            'preferred_payment_terms',
            'auto_accept_bids',
            'min_bid_margin',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_created_by(self, obj):
        if obj.created_by_id:
            return {'id': str(obj.created_by_id), 'name': obj.created_by.get_full_name() or obj.created_by.username}
        return None


class TransporterSerializer(serializers.ModelSerializer):
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    verified_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by = serializers.SerializerMethodField()

    class Meta:
        model = Transporter
        fields = [
            'id',
            'name',
            'contact_person',
            'phone',
            'email',
            'gstin',
            'pan_number',
            'address',
            'city',
            'state',
            'pincode',
            'owned_vehicles',
            'hired_vehicles',
            'vehicle_types',
            'status',
            'is_verified',
            'verified_at',
            'verified_by_id',
            'total_bids_placed',
            'total_loads_won',
            'total_loads_completed',
            'average_rating',
            'on_time_delivery_rate',
            'preferred_routes',
            'preferred_vehicle_types',
            'min_load_value',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_created_by(self, obj):
        if obj.created_by_id:
            return {'id': str(obj.created_by_id), 'name': obj.created_by.get_full_name() or obj.created_by.username}
        return None


class FreightLoadSerializer(serializers.ModelSerializer):
    shipper_id = serializers.UUIDField(write_only=True)
    shipper = serializers.SerializerMethodField()
    awarded_transporter_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    awarded_bid_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    linked_trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    shipper_detail = serializers.SerializerMethodField()
    awarded_transporter = serializers.SerializerMethodField()
    awarded_bid = serializers.SerializerMethodField()

    class Meta:
        model = FreightLoad
        fields = [
            'id',
            'load_number',
            'shipper_id',
            'shipper',
            'shipper_detail',
            'load_type',
            'commodity',
            'commodity_description',
            'weight_kg',
            'volume_cbm',
            'package_count',
            'package_type',
            'length_cm',
            'width_cm',
            'height_cm',
            'origin',
            'origin_latitude',
            'origin_longitude',
            'destination',
            'destination_latitude',
            'destination_longitude',
            'distance_km',
            'route_waypoints',
            'pickup_from',
            'pickup_to',
            'delivery_by',
            'estimated_transit_hours',
            'required_vehicle_type',
            'required_capacity_kg',
            'requires_reefer',
            'reefer_temp_min',
            'reefer_temp_max',
            'requires_hazardous_permit',
            'hazardous_class',
            'budget_freight',
            'min_expected_rate',
            'payment_terms_days',
            'payment_mode',
            'bidding_ends_at',
            'min_bid_amount',
            'auto_award',
            'auto_award_criteria',
            'documents',
            'status',
            'awarded_transporter_id',
            'awarded_transporter',
            'awarded_bid_id',
            'awarded_bid',
            'awarded_at',
            'linked_trip_id',
            'view_count',
            'bid_count',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_shipper(self, obj):
        if obj.shipper_id:
            return {'id': str(obj.shipper_id), 'name': obj.shipper.name}
        return None

    def get_shipper_detail(self, obj):
        if obj.shipper_id:
            return {
                'id': str(obj.shipper_id),
                'name': obj.shipper.name,
                'contact_person': obj.shipper.contact_person,
                'phone': obj.shipper.phone,
                'email': obj.shipper.email,
                'city': obj.shipper.city,
                'state': obj.shipper.state,
            }
        return None

    def get_awarded_transporter(self, obj):
        if obj.awarded_transporter_id:
            return {'id': str(obj.awarded_transporter_id), 'name': obj.awarded_transporter.name}
        return None

    def get_awarded_bid(self, obj):
        if obj.awarded_bid_id:
            return {'id': str(obj.awarded_bid_id), 'bid_amount': str(obj.awarded_bid.bid_amount)}
        return None


class LoadBidSerializer(serializers.ModelSerializer):
    load_id = serializers.UUIDField(write_only=True)
    transporter_id = serializers.UUIDField(write_only=True)
    transporter = serializers.SerializerMethodField()
    load = serializers.SerializerMethodField()
    responded_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    counter_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = LoadBid
        fields = [
            'id',
            'load_id',
            'load',
            'transporter_id',
            'transporter',
            'bid_amount',
            'rate_per_km',
            'includes_toll',
            'includes_loading_unloading',
            'includes_gst',
            'proposed_vehicle_type',
            'proposed_vehicle_number',
            'proposed_driver_name',
            'estimated_transit_hours',
            'payment_terms_days',
            'advance_percentage',
            'advance_amount',
            'vehicle_documents',
            'driver_documents',
            'status',
            'submitted_at',
            'responded_at',
            'responded_by_id',
            'response_notes',
            'counter_amount',
            'counter_notes',
            'counter_at',
            'counter_by_id',
            'notes',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'submitted_at', 'created_at', 'updated_at']

    def get_load(self, obj):
        if obj.load_id:
            return {'id': str(obj.load_id), 'load_number': obj.load.load_number}
        return None

    def get_transporter(self, obj):
        if obj.transporter_id:
            return {'id': str(obj.transporter_id), 'name': obj.transporter.name}
        return None


class LoadContractSerializer(serializers.ModelSerializer):
    load_id = serializers.UUIDField(write_only=True)
    shipper_id = serializers.UUIDField(write_only=True)
    transporter_id = serializers.UUIDField(write_only=True)
    bid_id = serializers.UUIDField(write_only=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    load = serializers.SerializerMethodField()
    shipper = serializers.SerializerMethodField()
    transporter = serializers.SerializerMethodField()
    bid = serializers.SerializerMethodField()

    class Meta:
        model = LoadContract
        fields = [
            'id',
            'contract_number',
            'load_id',
            'load',
            'shipper_id',
            'shipper',
            'transporter_id',
            'transporter',
            'bid_id',
            'bid',
            'agreed_freight',
            'payment_terms_days',
            'advance_percentage',
            'advance_amount',
            'penalty_per_day_delay',
            'detention_free_hours',
            'detention_rate_per_hour',
            'transit_insurance_required',
            'insurance_value',
            'insurance_policy_number',
            'status',
            'activated_at',
            'completed_at',
            'dispute_notes',
            'dispute_resolved_at',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_load(self, obj):
        if obj.load_id:
            return {'id': str(obj.load_id), 'load_number': obj.load.load_number}
        return None

    def get_shipper(self, obj):
        if obj.shipper_id:
            return {'id': str(obj.shipper_id), 'name': obj.shipper.name}
        return None

    def get_transporter(self, obj):
        if obj.transporter_id:
            return {'id': str(obj.transporter_id), 'name': obj.transporter.name}
        return None

    def get_bid(self, obj):
        if obj.bid_id:
            return {'id': str(obj.bid_id), 'bid_amount': str(obj.bid.bid_amount)}
        return None


class LoadPaymentSerializer(serializers.ModelSerializer):
    contract_id = serializers.UUIDField(write_only=True)
    load_id = serializers.UUIDField(write_only=True)
    triggered_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    released_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = LoadPayment
        fields = [
            'id',
            'contract_id',
            'load_id',
            'payment_type',
            'amount',
            'status',
            'held_in_escrow',
            'escrow_released_at',
            'escrow_released_by_id',
            'payment_mode',
            'payment_reference',
            'utr_number',
            'tds_deducted',
            'tds_section',
            'tds_certificate_number',
            'triggered_by_id',
            'released_by_id',
            'released_at',
            'notes',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class LoadReviewSerializer(serializers.ModelSerializer):
    load_id = serializers.UUIDField(write_only=True)
    contract_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = LoadReview
        fields = [
            'id',
            'load_id',
            'contract_id',
            'transporter_rating',
            'transporter_punctuality',
            'transporter_communication',
            'transporter_vehicle_condition',
            'transporter_driver_behavior',
            'transporter_feedback',
            'shipper_rating',
            'shipper_payment_timeliness',
            'shipper_loading_facility',
            'shipper_documentation',
            'shipper_feedback',
            'submitted_by_shipper',
            'submitted_by_transporter',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class MarketplaceDisputeSerializer(serializers.ModelSerializer):
    load_id = serializers.UUIDField(write_only=True)
    contract_id = serializers.UUIDField(write_only=True)
    raised_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    assigned_mediator_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    resolved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = MarketplaceDispute
        fields = [
            'id',
            'dispute_number',
            'load_id',
            'contract_id',
            'raised_by_id',
            'against_party',
            'dispute_type',
            'description',
            'claimed_amount',
            'evidence_documents',
            'status',
            'assigned_mediator_id',
            'resolution',
            'resolution_amount',
            'resolution_notes',
            'resolved_at',
            'resolved_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
