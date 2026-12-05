from django.apps import apps
from rest_framework import serializers

from fleet_trips.models import FleetTripReschedule
from tenants.models import default_branch_for

from .models import (
    DriverAdvance,
    DriverAdvanceRecovery,
    DriverBonus,
    DriverExpenseSettlement,
    DriverLeave,
    DriverPayPolicy,
    DriverRestPeriod,
    DriverSafetyEvent,
    DriverSalaryAdjustment,
    DriverSalaryPayment,
    DriverSalaryRecord,
    DriverScoreCard,
    DriverTripEarning,
    FleetDispatchChecklist,
    FleetDispatchChecklistItem,
    FleetDispatchChecklistTemplate,
    FleetDispatchException,
    FleetDriver,
    FleetDriverAttendance,
    FleetDriverSchedule,
    FleetDriverViolation,
)

Document = apps.get_model('documents', 'Document')
User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')
Branch = apps.get_model('tenants', 'Branch')
FleetVehicle = apps.get_model('fleet_vehicles', 'FleetVehicle')
FleetTrip = apps.get_model('fleet_trips', 'FleetTrip')
TripExpenseLine = apps.get_model('fleet_billing', 'TripExpenseLine')
DriverPayPolicy = apps.get_model('fleet_drivers', 'DriverPayPolicy')
DriverSalaryRecord = apps.get_model('fleet_drivers', 'DriverSalaryRecord')
DriverAdvance = apps.get_model('fleet_drivers', 'DriverAdvance')


class FleetDriverSerializer(serializers.ModelSerializer):
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    branch = serializers.SerializerMethodField()
    assigned_vehicle_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    assigned_vehicle = serializers.SerializerMethodField()
    user_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    user = serializers.SerializerMethodField()
    compliance = serializers.SerializerMethodField()

    class Meta:
        model = FleetDriver
        fields = [
            'id',
            'name',
            'contact_phone',
            'reference_code',
            'user_id',
            'user',
            'status',
            'licence_number',
            'licence_class',
            'licence_issued_on',
            'licence_expires_on',
            'licence_state',
            'badge_number',
            'badge_expires_on',
            'medical_certificate_number',
            'medical_issued_on',
            'medical_expires_on',
            'medical_doctor',
            'medical_hospital',
            'employee_id',
            'date_of_joining',
            'date_of_birth',
            'blood_group',
            'emergency_contact_name',
            'emergency_contact_phone',
            'bank_account_number',
            'bank_ifsc',
            'bank_name',
            'pan_number',
            'aadhaar_number',
            'assigned_vehicle_id',
            'assigned_vehicle',
            'assigned_branch',
            'shift_preference',
            'is_compliant',
            'compliance_notes',
            'notes',
            'branch_id',
            'branch',
            'compliance',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_branch(self, obj):
        if obj.branch_id:
            return {'id': str(obj.branch_id), 'name': obj.branch.name}
        return None

    def get_assigned_vehicle(self, obj):
        if obj.assigned_vehicle_id:
            return {'id': str(obj.assigned_vehicle_id), 'registration_number': obj.assigned_vehicle.registration_number}
        return None

    def get_user(self, obj):
        if obj.user_id:
            return {'id': str(obj.user_id), 'name': obj.user.get_full_name() or obj.user.username}
        return None

    def get_compliance(self, obj):
        return obj.compliance_status

    def validate(self, attrs):
        tenant = self.context['tenant']
        branch_id = attrs.pop('branch_id', None)
        if branch_id:
            branch = Branch.objects.filter(tenant=tenant, id=branch_id).first()
            if not branch:
                raise serializers.ValidationError({'branch_id': 'Branch not found in this workspace.'})
            attrs['branch'] = branch
        elif not self.instance:
            attrs['branch'] = default_branch_for(tenant.id)

        return attrs


class DriverLeaveSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    driver = serializers.SerializerMethodField()
    applied_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    approved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    replacement_driver_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    attachment_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = DriverLeave
        fields = [
            'id',
            'driver_id',
            'driver',
            'leave_type',
            'starts_on',
            'ends_on',
            'total_days',
            'reason',
            'status',
            'applied_by_id',
            'applied_at',
            'approved_by_id',
            'approved_at',
            'rejection_reason',
            'replacement_driver_id',
            'attachment_id',
            'created_at',
        ]
        read_only_fields = ['id', 'applied_at', 'created_at']

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}


class DriverRestPeriodSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    driver = serializers.SerializerMethodField()
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = DriverRestPeriod
        fields = [
            'id',
            'driver_id',
            'driver',
            'rest_type',
            'starts_at',
            'ends_at',
            'required_hours',
            'actual_hours',
            'status',
            'trip_id',
            'notes',
            'created_by_id',
            'duration_hours',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'duration_hours', 'created_at', 'updated_at']

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}


class FleetDriverScheduleSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    driver = serializers.SerializerMethodField()
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetDriverSchedule
        fields = [
            'id',
            'driver_id',
            'driver',
            'kind',
            'starts_at',
            'ends_at',
            'note',
            'active',
            'created_by_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}


# Payroll Serializers
class DriverSalaryRecordSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    driver = serializers.SerializerMethodField()
    submitted_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    approved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    trip_earnings_amount = serializers.SerializerMethodField()
    gross_earnings_amount = serializers.SerializerMethodField()
    expense_reimbursement_amount = serializers.SerializerMethodField()

    class Meta:
        model = DriverSalaryRecord
        fields = [
            'id',
            'driver_id',
            'driver',
            'period_start',
            'settlement_number',
            'salary_amount',
            'status',
            'submitted_by_id',
            'submitted_at',
            'approved_by_id',
            'approved_at',
            'review_note',
            'notes',
            'trip_earnings_amount',
            'gross_earnings_amount',
            'expense_reimbursement_amount',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}

    def get_trip_earnings_amount(self, obj):
        return f'{obj.trip_earnings_amount:.2f}'

    def get_gross_earnings_amount(self, obj):
        return f'{obj.gross_earnings_amount:.2f}'

    def get_expense_reimbursement_amount(self, obj):
        return f'{obj.driver_expense_reimbursement_amount:.2f}'


class DriverExpenseSettlementSerializer(serializers.ModelSerializer):
    salary_record_id = serializers.UUIDField(write_only=True)
    expense_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = DriverExpenseSettlement
        fields = ['id', 'salary_record_id', 'expense_id', 'amount', 'created_at']
        read_only_fields = ['id', 'created_at']


class DriverSalaryPaymentSerializer(serializers.ModelSerializer):
    salary_record_id = serializers.UUIDField(write_only=True)
    source_account_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = DriverSalaryPayment
        fields = [
            'id',
            'salary_record_id',
            'source_account_id',
            'amount',
            'payment_date',
            'payment_reference',
            'idempotency_key',
            'notes',
            'created_by_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class DriverSalaryAdjustmentSerializer(serializers.ModelSerializer):
    salary_record_id = serializers.UUIDField(write_only=True)
    evidence_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    original_payment_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    submitted_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    approved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = DriverSalaryAdjustment
        fields = [
            'id',
            'salary_record_id',
            'kind',
            'category',
            'amount',
            'reason',
            'evidence_id',
            'original_payment_id',
            'adjustment_date',
            'status',
            'submitted_by_id',
            'approved_by_id',
            'reviewed_at',
            'review_note',
            'idempotency_key',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class DriverAdvanceSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    driver = serializers.SerializerMethodField()
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = DriverAdvance
        fields = [
            'id',
            'driver_id',
            'driver',
            'amount',
            'status',
            'given_date',
            'reference',
            'idempotency_key',
            'notes',
            'created_by_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}


class DriverAdvanceRecoverySerializer(serializers.ModelSerializer):
    advance_id = serializers.UUIDField(write_only=True)
    salary_record_id = serializers.UUIDField(write_only=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = DriverAdvanceRecovery
        fields = ['id', 'advance_id', 'salary_record_id', 'amount', 'idempotency_key', 'created_by_id', 'created_at']
        read_only_fields = ['id', 'created_at']


class DriverPayPolicySerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    driver = serializers.SerializerMethodField()
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = DriverPayPolicy
        fields = [
            'id',
            'driver_id',
            'driver',
            'basis',
            'rate',
            'effective_from',
            'effective_to',
            'created_by_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}


class DriverTripEarningSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True)
    policy_id = serializers.UUIDField(write_only=True)
    salary_record_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    driver = serializers.SerializerMethodField()

    class Meta:
        model = DriverTripEarning
        fields = [
            'id',
            'driver_id',
            'driver',
            'trip_id',
            'policy_id',
            'salary_record_id',
            'basis',
            'trip_date',
            'units',
            'rate_snapshot',
            'amount',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}


# Safety Serializers
class DriverSafetyEventSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = DriverSafetyEvent
        fields = [
            'id',
            'driver_id',
            'trip_id',
            'vehicle_id',
            'event_type',
            'severity',
            'latitude',
            'longitude',
            'speed_kmph',
            'threshold_value',
            'actual_value',
            'g_force',
            'duration_seconds',
            'occurred_at',
            'source',
            'metadata',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class DriverScoreCardSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    driver = serializers.SerializerMethodField()
    calculated_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = DriverScoreCard
        fields = [
            'id',
            'driver_id',
            'driver',
            'period',
            'period_start',
            'period_end',
            'total_trips',
            'total_km',
            'total_hours',
            'harsh_braking_count',
            'harsh_acceleration_count',
            'over_speeding_count',
            'sharp_turn_count',
            'total_safety_events',
            'safety_score',
            'on_time_delivery_rate',
            'fuel_efficiency_kmpl',
            'fuel_efficiency_score',
            'idle_time_percentage',
            'overall_score',
            'rating',
            'bonus_eligible',
            'bonus_amount',
            'penalty_amount',
            'calculated_by_id',
            'calculated_at',
        ]
        read_only_fields = ['id', 'calculated_at']

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}


class DriverBonusSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    scorecard_id = serializers.UUIDField(write_only=True)
    approved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = DriverBonus
        fields = [
            'id',
            'driver_id',
            'scorecard_id',
            'bonus_type',
            'amount',
            'status',
            'approved_by_id',
            'approved_at',
            'paid_at',
            'payment_reference',
            'notes',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# Violation & Attendance Serializers
class FleetDriverViolationSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    reported_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    resolved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    driver = serializers.SerializerMethodField()

    class Meta:
        model = FleetDriverViolation
        fields = [
            'id',
            'driver_id',
            'branch_id',
            'violation_type',
            'severity',
            'status',
            'occurred_at',
            'location',
            'latitude',
            'longitude',
            'description',
            'police_report_number',
            'fine_amount',
            'vehicle_id',
            'trip_id',
            'photos',
            'documents',
            'resolved_at',
            'resolved_by_id',
            'resolution_notes',
            'corrective_action',
            'reported_by_id',
            'reported_at',
            'driver',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'reported_at', 'created_at', 'updated_at']

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}


class FleetDriverAttendanceSerializer(serializers.ModelSerializer):
    driver_id = serializers.UUIDField(write_only=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    leave_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    recorded_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    driver = serializers.SerializerMethodField()

    class Meta:
        model = FleetDriverAttendance
        fields = [
            'id',
            'driver_id',
            'branch_id',
            'date',
            'status',
            'check_in_time',
            'check_out_time',
            'shift_start',
            'shift_end',
            'check_in_latitude',
            'check_in_longitude',
            'check_out_latitude',
            'check_out_longitude',
            'leave_id',
            'notes',
            'recorded_by_id',
            'driver',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_driver(self, obj):
        return {'id': str(obj.driver_id), 'name': obj.driver.name}


# Dispatch Checklist Serializers
class FleetDispatchChecklistSerializer(serializers.ModelSerializer):
    dispatch_plan_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True)
    template_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    verified_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetDispatchChecklist
        fields = [
            'id',
            'dispatch_plan_id',
            'trip_id',
            'template_id',
            'status',
            'verified_by_id',
            'verified_at',
            'loading_started_at',
            'loading_completed_at',
            'loaded_weight_kg',
            'seal_number',
            'seal_verified',
            'notes',
            'failure_reason',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class FleetDispatchChecklistTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = FleetDispatchChecklistTemplate
        fields = ['id', 'name', 'description', 'items', 'is_active', 'created_by_id', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class FleetDispatchChecklistItemSerializer(serializers.ModelSerializer):
    checklist_id = serializers.UUIDField(write_only=True)
    text = serializers.CharField(source='description', max_length=200)
    completed = serializers.BooleanField(source='is_completed', required=False)

    class Meta:
        model = FleetDispatchChecklistItem
        fields = [
            'id',
            'checklist_id',
            'template_item_id',
            'text',
            'required',
            'completed',
            'completed_by_id',
            'completed_at',
            'notes',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


# Trip Reschedule & Dispatch Exception Serializers
class FleetTripRescheduleSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    requested_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    approved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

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
            'requested_by_id',
            'requested_at',
            'approved_by_id',
            'approved_at',
            'rejection_reason',
            'customer_notified',
            'customer_notified_at',
            'notes',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'requested_at', 'created_at', 'updated_at']


class FleetDispatchExceptionSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    driver_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    acknowledged_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    resolved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetDispatchException
        fields = [
            'id',
            'trip_id',
            'branch_id',
            'driver_id',
            'vehicle_id',
            'exception_type',
            'severity',
            'status',
            'occurred_at',
            'acknowledged_at',
            'acknowledged_by_id',
            'resolved_at',
            'resolved_by_id',
            'description',
            'resolution_notes',
            'delay_minutes',
            'cost_impact',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'occurred_at', 'created_at', 'updated_at']
