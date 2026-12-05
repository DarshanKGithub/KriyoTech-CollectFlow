from django.apps import apps
from rest_framework import serializers

from .models import (
    ClaimDocument,
    ClaimSettlement,
    InsuranceBroker,
    InsuranceClaim,
    InsurancePolicy,
    InsurancePremiumPayment,
    InsuranceRenewal,
)

Document = apps.get_model('documents', 'Document')
User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')
FleetVehicle = apps.get_model('fleet_vehicles', 'FleetVehicle')
FleetDriver = apps.get_model('fleet_drivers', 'FleetDriver')
FleetTrip = apps.get_model('fleet_trips', 'FleetTrip')


class InsurancePolicySerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    driver_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    cancelled_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    policy_document_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()
    driver = serializers.SerializerMethodField()
    is_renewal_due = serializers.SerializerMethodField()

    class Meta:
        model = InsurancePolicy
        fields = [
            'id',
            'policy_number',
            'policy_type',
            'insurer_name',
            'insurer_branch',
            'insurer_contact_person',
            'insurer_phone',
            'insurer_email',
            'sum_insured',
            'premium_amount',
            'gst_amount',
            'total_premium',
            'start_date',
            'end_date',
            'payment_frequency',
            'vehicle_id',
            'driver_id',
            'vehicle',
            'driver',
            'deductible_amount',
            'coverage_details',
            'addon_covers',
            'policy_document_id',
            'endorsement_documents',
            'auto_renew',
            'renewal_notice_days',
            'last_renewal_date',
            'next_renewal_date',
            'status',
            'cancellation_reason',
            'cancelled_at',
            'cancelled_by_id',
            'paid_premium',
            'outstanding_premium',
            'last_premium_paid_at',
            'notes',
            'created_by_id',
            'is_renewal_due',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None

    def get_driver(self, obj):
        if obj.driver_id:
            return {'id': str(obj.driver_id), 'name': obj.driver.name}
        return None

    def get_is_renewal_due(self, obj):
        return obj.is_renewal_due()


class InsuranceClaimSerializer(serializers.ModelSerializer):
    policy_id = serializers.UUIDField(write_only=True)
    vehicle_id = serializers.UUIDField(write_only=True)
    driver_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    survey_report_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    dispute_resolved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    policy = serializers.SerializerMethodField()
    vehicle = serializers.SerializerMethodField()
    driver = serializers.SerializerMethodField()

    class Meta:
        model = InsuranceClaim
        fields = [
            'id',
            'claim_number',
            'insurer_claim_number',
            'policy_id',
            'policy',
            'claim_type',
            'incident_date',
            'incident_location',
            'incident_latitude',
            'incident_longitude',
            'vehicle_id',
            'vehicle',
            'driver_id',
            'driver',
            'trip_id',
            'description',
            'cause_of_loss',
            'estimated_loss',
            'assessed_loss',
            'salvage_value',
            'deductible_applied',
            'claim_amount',
            'approved_amount',
            'settled_amount',
            'third_party_involved',
            'third_party_name',
            'third_party_contact',
            'third_party_vehicle',
            'third_party_insurer',
            'fir_number',
            'fir_date',
            'police_station',
            'injuries',
            'injury_details',
            'fatalities',
            'hospitalized',
            'surveyor_name',
            'surveyor_contact',
            'surveyor_appointment_date',
            'survey_report_id',
            'survey_remarks',
            'documents',
            'status',
            'priority',
            'settlement_mode',
            'garage_name',
            'garage_contact',
            'repair_started_at',
            'repair_completed_at',
            'is_disputed',
            'dispute_reason',
            'dispute_resolved_at',
            'dispute_resolved_by_id',
            'subrogation_potential',
            'subrogation_notes',
            'tpa_name',
            'tpa_claim_number',
            'notes',
            'created_by_id',
            'intimated_at',
            'registered_at',
            'documents_submitted_at',
            'survey_completed_at',
            'approved_at',
            'settled_at',
            'closed_at',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'claim_number', 'intimated_at', 'created_at', 'updated_at']

    def get_policy(self, obj):
        if obj.policy_id:
            return {'id': str(obj.policy_id), 'policy_number': obj.policy.policy_number}
        return None

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None

    def get_driver(self, obj):
        if obj.driver_id:
            return {'id': str(obj.driver_id), 'name': obj.driver.name}
        return None


class ClaimDocumentSerializer(serializers.ModelSerializer):
    claim_id = serializers.UUIDField(write_only=True)
    document_id = serializers.UUIDField(write_only=True)
    uploaded_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = ClaimDocument
        fields = [
            'id',
            'claim_id',
            'document_type',
            'document_id',
            'description',
            'is_mandatory',
            'uploaded_by_id',
            'uploaded_at',
        ]
        read_only_fields = ['id', 'uploaded_at']


class ClaimSettlementSerializer(serializers.ModelSerializer):
    claim_id = serializers.UUIDField(write_only=True)
    approved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    paid_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = ClaimSettlement
        fields = [
            'id',
            'claim_id',
            'settlement_number',
            'settlement_type',
            'amount',
            'tds_amount',
            'net_amount',
            'status',
            'approved_by_id',
            'approved_at',
            'paid_at',
            'paid_by_id',
            'payment_reference',
            'utr_number',
            'bank_account',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class InsurancePremiumPaymentSerializer(serializers.ModelSerializer):
    policy_id = serializers.UUIDField(write_only=True)
    paid_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    receipt_document_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = InsurancePremiumPayment
        fields = [
            'id',
            'policy_id',
            'installment_number',
            'due_date',
            'amount_due',
            'amount_paid',
            'status',
            'paid_at',
            'paid_by_id',
            'payment_reference',
            'utr_number',
            'payment_mode',
            'late_fee',
            'penalty_interest',
            'receipt_document_id',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class InsuranceRenewalSerializer(serializers.ModelSerializer):
    policy_id = serializers.UUIDField(write_only=True)
    quotation_document_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    decided_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    renewed_policy_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = InsuranceRenewal
        fields = [
            'id',
            'policy_id',
            'renewal_number',
            'renewal_due_date',
            'quoted_premium',
            'quoted_sum_insured',
            'premium_change_percentage',
            'insurer_quotation_ref',
            'quotation_date',
            'quotation_valid_till',
            'quotation_document_id',
            'negotiated_premium',
            'negotiation_notes',
            'status',
            'decision_date',
            'decided_by_id',
            'decline_reason',
            'renewed_policy_id',
            'renewed_at',
            'new_policy_number',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class InsuranceBrokerSerializer(serializers.ModelSerializer):
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = InsuranceBroker
        fields = [
            'id',
            'name',
            'contact_person',
            'phone',
            'email',
            'address',
            'license_number',
            'license_expiry',
            'commission_rate',
            'is_active',
            'preferred_insurers',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
