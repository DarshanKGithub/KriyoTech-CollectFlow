# Import related models using string references to avoid circular imports
from django.apps import apps
from rest_framework import serializers

from fleet_compliance.models import FleetVehicleDocument
from tenants.models import default_branch_for

from .models import (
    FleetMaintenanceRecord,
    FleetMaintenanceWorkOrder,
    FleetVehicle,
    FleetVehiclePerformance,
    FleetVehicleRegistration,
    Incident,
    IncidentAttachment,
    IncidentTimeline,
    PartCategory,
    RoadsideAssistanceVendor,
    SparePart,
    StockAlert,
    StockMovement,
    Tyre,
    TyreBrand,
    TyreModel,
    TyreRetread,
    TyreRotation,
    TyreRotationSchedule,
    Workshop,
    WorkshopStock,
)

Document = apps.get_model('documents', 'Document')
User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')
Branch = apps.get_model('tenants', 'Branch')
Vendor = apps.get_model('vendors', 'Vendor')
FleetTrip = apps.get_model('fleet_trips', 'FleetTrip')
FleetDriver = apps.get_model('fleet_drivers', 'FleetDriver')


class FleetVehicleSerializer(serializers.ModelSerializer):
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    branch = serializers.SerializerMethodField()
    registration_details = serializers.SerializerMethodField()
    performance_summary = serializers.SerializerMethodField()

    class Meta:
        model = FleetVehicle
        fields = [
            'id',
            'registration_number',
            'normalized_registration',
            'make_model',
            'vehicle_type',
            'capacity_unit',
            'capacity',
            'powertrain_type',
            'expected_km_per_litre',
            'battery_capacity_kwh',
            'usable_battery_capacity_kwh',
            'energy_consumption_wh_per_km',
            'charging_port_type',
            'max_charging_power_kw',
            'max_ac_charging_power_kw',
            'range_wltp_km',
            'range_real_world_km',
            'battery_health_pct',
            'battery_cycle_count',
            'battery_last_calibrated_at',
            'battery_warranty_expires_at',
            'battery_serial_number',
            'battery_chemistry',
            'preferred_charging_networks',
            'home_charging_installed',
            'home_charging_power_kw',
            'depot_charging_installed',
            'depot_charging_power_kw',
            'electricity_cost_per_kwh',
            'preferred_charging_hours',
            'ownership_type',
            'status',
            'notes',
            'branch_id',
            'branch',
            'registration_details',
            'performance_summary',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'normalized_registration', 'created_at', 'updated_at']

    def get_branch(self, obj):
        if obj.branch_id:
            return {'id': str(obj.branch_id), 'name': obj.branch.name}
        return None

    def get_registration_details(self, obj):
        try:
            reg = obj.registration_details
            return {
                'registration_expiry': reg.registration_expiry,
                'fitness_expiry': reg.fitness_expiry,
                'insurance_expiry': reg.insurance_expiry,
                'puc_expiry': reg.puc_expiry,
                'fastag_id': reg.fastag_id,
            }
        except FleetVehicleRegistration.DoesNotExist:
            return None

    def get_performance_summary(self, obj):
        latest = obj.performance_records.order_by('-period_start').first()
        if latest:
            return {
                'period': latest.period,
                'total_km': str(latest.total_km),
                'avg_km_per_ltr': str(latest.avg_km_per_ltr) if latest.avg_km_per_ltr else None,
                'utilization_pct': str(latest.utilization_pct),
            }
        return None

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

        registration_number = attrs.get('registration_number', getattr(self.instance, 'registration_number', None))
        if registration_number:
            attrs['normalized_registration'] = ''.join(ch for ch in registration_number.upper() if ch.isalnum())

        return attrs


class FleetVehicleDocumentSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    document_id = serializers.UUIDField(write_only=True)
    uploaded_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetVehicleDocument
        fields = [
            'id',
            'vehicle_id',
            'document_id',
            'kind',
            'document_number',
            'issued_on',
            'expires_on',
            'notes',
            'uploaded_by_id',
            'branch_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class FleetMaintenanceRecordSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    receipt_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetMaintenanceRecord
        fields = [
            'id',
            'vehicle_id',
            'category',
            'failure_code',
            'breakdown_at',
            'returned_to_service_at',
            'description',
            'service_date',
            'odometer_km',
            'cost',
            'vendor',
            'next_due_date',
            'next_due_odometer_km',
            'notes',
            'receipt_id',
            'created_by_id',
            'branch_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class FleetMaintenanceWorkOrderSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    source_service_id = serializers.UUIDField(write_only=True)
    completed_service_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    approved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetMaintenanceWorkOrder
        fields = [
            'id',
            'vehicle_id',
            'source_service_id',
            'completed_service_id',
            'description',
            'due_odometer_km',
            'trigger_odometer_km',
            'status',
            'starts_at',
            'ends_at',
            'workshop',
            'notes',
            'approved_by_id',
            'approved_at',
            'closed_at',
            'cancellation_reason',
            'branch_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# Tyre Serializers
class TyreBrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = TyreBrand
        fields = ['id', 'name', 'manufacturer', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class TyreModelSerializer(serializers.ModelSerializer):
    brand_id = serializers.UUIDField(write_only=True)
    brand = TyreBrandSerializer(read_only=True)

    class Meta:
        model = TyreModel
        fields = [
            'id',
            'brand_id',
            'brand',
            'name',
            'size',
            'ply_rating',
            'load_index',
            'speed_symbol',
            'original_tread_depth_mm',
            'max_retreads_allowed',
            'cost_new',
            'cost_retread',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class TyreSerializer(serializers.ModelSerializer):
    brand_id = serializers.UUIDField(write_only=True)
    model_id = serializers.UUIDField(write_only=True)
    vehicle_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    brand = TyreBrandSerializer(read_only=True)
    model = TyreModelSerializer(read_only=True)

    class Meta:
        model = Tyre
        fields = [
            'id',
            'brand_id',
            'model_id',
            'vehicle_id',
            'serial_number',
            'manufacture_date',
            'original_tread_depth_mm',
            'current_tread_depth_mm',
            'status',
            'position',
            'axle_number',
            'retread_count',
            'last_retread_date',
            'last_retread_tread_depth_mm',
            'total_km_run',
            'cost_per_km',
            'purchase_cost',
            'total_retread_cost',
            'scrapped_at',
            'scrap_reason',
            'brand',
            'model',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'cost_per_km', 'created_at', 'updated_at']


class TyreRotationSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    performed_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = TyreRotation
        fields = [
            'id',
            'vehicle_id',
            'trip_id',
            'rotation_date',
            'odometer_km',
            'performed_by_id',
            'rotation_pattern',
            'notes',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class TyreRetreadSerializer(serializers.ModelSerializer):
    tyre_id = serializers.UUIDField(write_only=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = TyreRetread
        fields = [
            'id',
            'tyre_id',
            'retread_date',
            'retread_number',
            'tread_depth_before_mm',
            'tread_depth_after_mm',
            'retread_cost',
            'retreader_name',
            'retreader_location',
            'warranty_km',
            'warranty_months',
            'notes',
            'created_by_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class TyreRotationScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = TyreRotationSchedule
        fields = [
            'id',
            'name',
            'vehicle_type',
            'rotation_interval_km',
            'rotation_pattern',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# Workshop & Parts Serializers
class PartCategorySerializer(serializers.ModelSerializer):
    parent_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    children = serializers.SerializerMethodField()

    class Meta:
        model = PartCategory
        fields = ['id', 'parent_id', 'name', 'description', 'is_active', 'children', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_children(self, obj):
        children = obj.children.filter(is_active=True)
        return PartCategorySerializer(children, many=True).data


class SparePartSerializer(serializers.ModelSerializer):
    category_id = serializers.UUIDField(write_only=True)
    category = PartCategorySerializer(read_only=True)
    compatible_vehicle_ids = serializers.ListField(child=serializers.UUIDField(), write_only=True, required=False)

    class Meta:
        model = SparePart
        fields = [
            'id',
            'category_id',
            'category',
            'part_number',
            'oem_part_number',
            'name',
            'description',
            'uom',
            'brand',
            'compatible_vehicle_ids',
            'compatible_vehicle_types',
            'min_stock_level',
            'max_stock_level',
            'reorder_level',
            'reorder_quantity',
            'standard_cost',
            'selling_price',
            'gst_rate',
            'hsnsac_code',
            'is_critical',
            'is_consumable',
            'lead_time_days',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class WorkshopSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workshop
        fields = [
            'id',
            'name',
            'code',
            'address',
            'city',
            'state',
            'pincode',
            'contact_person',
            'contact_phone',
            'contact_email',
            'gstin',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class WorkshopStockSerializer(serializers.ModelSerializer):
    workshop_id = serializers.UUIDField(write_only=True)
    part_id = serializers.UUIDField(write_only=True)
    workshop = WorkshopSerializer(read_only=True)
    part = SparePartSerializer(read_only=True)

    class Meta:
        model = WorkshopStock
        fields = [
            'id',
            'workshop_id',
            'part_id',
            'workshop',
            'part',
            'quantity_on_hand',
            'quantity_reserved',
            'quantity_on_order',
            'last_verified_at',
            'last_verified_by',
            'available_quantity',
            'is_below_reorder',
            'is_below_min',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'available_quantity', 'is_below_reorder', 'is_below_min', 'created_at', 'updated_at']


class StockMovementSerializer(serializers.ModelSerializer):
    workshop_id = serializers.UUIDField(write_only=True)
    part_id = serializers.UUIDField(write_only=True)
    performed_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = StockMovement
        fields = [
            'id',
            'workshop_id',
            'part_id',
            'movement_type',
            'source_type',
            'source_reference',
            'quantity',
            'unit_cost',
            'reference_number',
            'remarks',
            'performed_by_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class StockAlertSerializer(serializers.ModelSerializer):
    workshop_id = serializers.UUIDField(write_only=True)
    part_id = serializers.UUIDField(write_only=True)
    acknowledged_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = StockAlert
        fields = [
            'id',
            'workshop_id',
            'part_id',
            'alert_type',
            'status',
            'current_quantity',
            'threshold_quantity',
            'message',
            'acknowledged_by_id',
            'acknowledged_at',
            'resolved_at',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


# Incident Serializers
class IncidentSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    driver_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    reported_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    assigned_mechanic_vendor_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    resolved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = Incident
        fields = [
            'id',
            'incident_number',
            'incident_type',
            'severity',
            'status',
            'vehicle_id',
            'trip_id',
            'driver_id',
            'reported_by_id',
            'occurred_at',
            'latitude',
            'longitude',
            'address',
            'description',
            'damage_description',
            'third_party_involved',
            'third_party_details',
            'police_report_filed',
            'police_report_number',
            'insurance_claim_initiated',
            'insurance_claim_number',
            'assigned_mechanic_vendor_id',
            'assigned_at',
            'mechanic_arrived_at',
            'resolved_at',
            'resolved_by_id',
            'resolution_notes',
            'towing_cost',
            'repair_cost_estimate',
            'repair_cost_actual',
            'downtime_hours',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'incident_number', 'reported_at', 'created_at', 'updated_at']


class IncidentAttachmentSerializer(serializers.ModelSerializer):
    incident_id = serializers.UUIDField(write_only=True)
    uploaded_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = IncidentAttachment
        fields = ['id', 'incident_id', 'file', 'file_type', 'description', 'uploaded_by_id', 'created_at']
        read_only_fields = ['id', 'created_at']


class IncidentTimelineSerializer(serializers.ModelSerializer):
    incident_id = serializers.UUIDField(write_only=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = IncidentTimeline
        fields = [
            'id',
            'incident_id',
            'event_type',
            'description',
            'latitude',
            'longitude',
            'created_by_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class RoadsideAssistanceVendorSerializer(serializers.ModelSerializer):
    vendor_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = RoadsideAssistanceVendor
        fields = [
            'id',
            'vendor_id',
            'service_radius_km',
            'services_offered',
            'available_24x7',
            'response_time_sla_minutes',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# Vehicle Registration & Performance
class FleetVehicleRegistrationSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetVehicleRegistration
        fields = [
            'id',
            'vehicle_id',
            'branch_id',
            'registration_number',
            'registration_date',
            'registration_expiry',
            'registration_authority',
            'registration_state',
            'ownership_type',
            'owner_name',
            'owner_pan',
            'owner_address',
            'financier_name',
            'financier_address',
            'loan_account_number',
            'loan_outstanding',
            'loan_emi',
            'loan_end_date',
            'fastag_id',
            'fastag_provider',
            'fastag_vehicle_class',
            'fastag_wallet_balance',
            'fastag_linked_bank',
            'fastag_status',
            'fastag_kyc_status',
            'acquisition_date',
            'acquisition_cost',
            'acquisition_type',
            'dealer_name',
            'dealer_address',
            'total_km_run',
            'total_fuel_consumed_ltr',
            'total_maintenance_cost',
            'total_toll_cost',
            'total_revenue',
            'insurance_policy_number',
            'insurance_provider',
            'insurance_expiry',
            'insurance_premium',
            'insurance_type',
            'national_permit_number',
            'national_permit_expiry',
            'state_permits',
            'fitness_certificate_number',
            'fitness_expiry',
            'puc_certificate_number',
            'puc_expiry',
            'road_tax_paid_upto',
            'road_tax_amount',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class FleetVehiclePerformanceSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    profit = serializers.DecimalField(source='gross_profit', max_digits=18, decimal_places=2, required=False)
    avg_revenue_per_km = serializers.DecimalField(
        source='revenue_per_km', max_digits=10, decimal_places=2, allow_null=True, required=False
    )
    avg_cost_per_km = serializers.DecimalField(
        source='cost_per_km', max_digits=10, decimal_places=2, allow_null=True, required=False
    )
    breakdown_count = serializers.IntegerField(source='breakdowns', min_value=0, required=False)

    class Meta:
        model = FleetVehiclePerformance
        fields = [
            'id',
            'vehicle_id',
            'branch_id',
            'period',
            'period_start',
            'period_end',
            'total_days',
            'active_days',
            'utilization_pct',
            'total_km',
            'total_trips',
            'total_hours',
            'loaded_km',
            'empty_km',
            'fuel_consumed_ltr',
            'fuel_cost',
            'avg_km_per_ltr',
            'total_revenue',
            'total_cost',
            'profit',
            'avg_revenue_per_km',
            'avg_cost_per_km',
            'maintenance_cost',
            'toll_cost',
            'tyre_cost',
            'breakdown_count',
            'breakdown_hours',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
