from django.apps import apps
from rest_framework import serializers

from .models import (
    CustomerBillingContract,
    CustomerServiceRate,
    LorryReceipt,
    LorryReceiptSequence,
    LorryReceiptTemplate,
    TransportCollection,
    TransportCreditNote,
    TransportInvoice,
    TransportOrder,
    TripBillableService,
    TripCostCenter,
    TripDeliveryProof,
    TripExpenseLine,
    TripProfitabilitySummary,
    TripRevenueLine,
)

Document = apps.get_model('documents', 'Document')
User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')
Branch = apps.get_model('tenants', 'Branch')
FleetCustomer = apps.get_model('fleet', 'FleetCustomer')
FleetVehicle = apps.get_model('fleet_vehicles', 'FleetVehicle')
FleetDriver = apps.get_model('fleet_drivers', 'FleetDriver')
FleetTrip = apps.get_model('fleet_trips', 'FleetTrip')


class TransportOrderSerializer(serializers.ModelSerializer):
    customer_id = serializers.UUIDField(write_only=True)
    customer = serializers.SerializerMethodField()
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = TransportOrder
        fields = [
            'id',
            'order_number',
            'customer_id',
            'customer',
            'branch_id',
            'origin',
            'destination',
            'origin_latitude',
            'origin_longitude',
            'destination_latitude',
            'destination_longitude',
            'pickup_due_at',
            'delivery_due_at',
            'cargo_description',
            'required_vehicle_type',
            'load_quantity',
            'load_unit',
            'agreed_amount',
            'customer_reference',
            'status',
            'notes',
            'created_by',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_customer(self, obj):
        if obj.customer_id:
            return {'id': str(obj.customer_id), 'name': obj.customer.name}
        return None


class LorryReceiptSequenceSerializer(serializers.ModelSerializer):
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = LorryReceiptSequence
        fields = ['id', 'tenant', 'branch_id', 'year', 'next_number', 'prefix']
        read_only_fields = ['id']


class LorryReceiptSerializer(serializers.ModelSerializer):
    order_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    order = serializers.SerializerMethodField()
    trip = serializers.SerializerMethodField()

    class Meta:
        model = LorryReceipt
        fields = [
            'id',
            'lr_number',
            'lr_number_prefix',
            'lr_date',
            'order_id',
            'order',
            'trip_id',
            'trip',
            'customer_name',
            'origin',
            'destination',
            'trip_number',
            'vehicle_registration',
            'driver_name',
            'driver_license',
            'driver_phone',
            'consignor_name',
            'consignor_gstin',
            'consignor_pan',
            'consignor_address',
            'consignor_city',
            'consignor_state',
            'consignor_pincode',
            'consignor_contact_name',
            'consignor_phone',
            'consignor_email',
            'consignee_name',
            'consignee_gstin',
            'consignee_pan',
            'consignee_address',
            'consignee_city',
            'consignee_state',
            'consignee_pincode',
            'consignee_contact_name',
            'consignee_phone',
            'consignee_email',
            'goods_description',
            'goods_hsn_code',
            'package_count',
            'package_type',
            'weight_kg',
            'volume_cbm',
            'declared_value',
            'freight_amount',
            'freight_currency',
            'payment_type',
            'freight_charges',
            'additional_charges',
            'total_amount',
            'gst_rate',
            'cgst_amount',
            'sgst_amount',
            'igst_amount',
            'cess_amount',
            'total_tax',
            'eway_bill_number',
            'eway_bill_date',
            'invoice_reference',
            'purchase_order_reference',
            'delivery_instructions',
            'status',
            'version',
            'parent_lr',
            'amendment_number',
            'amendment_reason',
            'cancellation_reason',
            'cancelled_at',
            'cancelled_by',
            'qr_code_data',
            'digital_signature',
            'qr_code_image',
            'branch_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_order(self, obj):
        if obj.order_id:
            return {'id': str(obj.order_id), 'order_number': obj.order.order_number}
        return None

    def get_trip(self, obj):
        if obj.trip_id:
            return {'id': str(obj.trip_id), 'trip_number': obj.trip.trip_number}
        return None


class LorryReceiptTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = LorryReceiptTemplate
        fields = [
            'id',
            'name',
            'description',
            'default_consignor_name',
            'default_consignor_gstin',
            'default_consignor_address',
            'default_consignor_city',
            'default_consignor_state',
            'default_consignor_pincode',
            'default_consignor_contact_name',
            'default_consignor_phone',
            'default_consignor_email',
            'default_consignee_name',
            'default_consignee_gstin',
            'default_consignee_address',
            'default_consignee_city',
            'default_consignee_state',
            'default_consignee_pincode',
            'default_consignee_contact_name',
            'default_consignee_phone',
            'default_consignee_email',
            'default_goods_description',
            'default_goods_hsn_code',
            'default_package_type',
            'default_package_count',
            'default_freight_amount',
            'default_freight_currency',
            'default_payment_type',
            'default_gst_rate',
            'is_active',
            'created_by',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class TripRevenueLineSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = TripRevenueLine
        fields = ['id', 'trip_id', 'description', 'amount', 'is_estimated', 'status', 'created_at']
        read_only_fields = ['id', 'created_at']


class TripExpenseLineSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    receipt_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = TripExpenseLine
        fields = [
            'id',
            'trip_id',
            'category',
            'description',
            'amount',
            'is_refund',
            'budgeted_amount',
            'quantity_litres',
            'fuel_fill_type',
            'odometer_km',
            'incurred_at',
            'payee',
            'payment_reference',
            'paid_by_driver',
            'idempotency_key',
            'receipt_id',
            'is_estimated',
            'status',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class TripProfitabilitySummarySerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    vehicle_id = serializers.UUIDField(write_only=True)
    driver_id = serializers.UUIDField(write_only=True)
    customer_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = TripProfitabilitySummary
        fields = [
            'id',
            'trip_id',
            'period',
            'period_start',
            'period_end',
            'freight_revenue',
            'detention_revenue',
            'additional_service_revenue',
            'total_revenue',
            'fuel_expense',
            'toll_expense',
            'loading_unloading_expense',
            'allowance_expense',
            'permit_expense',
            'repair_maintenance_expense',
            'parking_expense',
            'commission_expense',
            'other_expense',
            'driver_salary_expense',
            'detention_cost',
            'total_expense',
            'gross_margin',
            'margin_percentage',
            'revenue_per_km',
            'expense_per_km',
            'margin_per_km',
            'fuel_efficiency_kmpl',
            'vehicle_id',
            'driver_id',
            'customer_id',
            'origin',
            'destination',
            'lane_key',
            'is_finalized',
            'finalized_at',
            'finalized_by',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class TripCostCenterSerializer(serializers.ModelSerializer):
    class Meta:
        model = TripCostCenter
        fields = [
            'id',
            'cost_center_type',
            'cost_center_id',
            'cost_center_name',
            'cost_center_code',
            'period_start',
            'period_end',
            'trip_count',
            'total_distance_km',
            'total_revenue',
            'total_expense',
            'gross_margin',
            'margin_percentage',
            'revenue_breakdown',
            'expense_breakdown',
            'top_profitable_trips',
            'top_loss_trips',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class CustomerBillingContractSerializer(serializers.ModelSerializer):
    customer_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = CustomerBillingContract
        fields = ['id', 'customer_id', 'reference', 'starts_on', 'ends_on', 'freight_rate', 'payment_days', 'terms']
        read_only_fields = ['id']


class CustomerServiceRateSerializer(serializers.ModelSerializer):
    contract_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = CustomerServiceRate
        fields = ['id', 'contract_id', 'code', 'name', 'unit', 'unit_rate']
        read_only_fields = ['id']


class TripBillableServiceSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    order_id = serializers.UUIDField(write_only=True)
    rate_id = serializers.UUIDField(write_only=True)
    recorded_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = TripBillableService
        fields = ['id', 'trip_id', 'order_id', 'rate_id', 'quantity', 'note', 'recorded_by_id', 'recorded_at']
        read_only_fields = ['id', 'recorded_at']


class TransportInvoiceSerializer(serializers.ModelSerializer):
    customer_id = serializers.UUIDField(write_only=True)
    order_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True)
    issued_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = TransportInvoice
        fields = [
            'id',
            'customer_id',
            'order_id',
            'trip_id',
            'invoice_number',
            'invoice_date',
            'due_date',
            'amount',
            'taxable_amount',
            'gst_rate',
            'cgst_amount',
            'sgst_amount',
            'igst_amount',
            'is_rcm',
            'irn',
            'ack_number',
            'billing_snapshot',
            'status',
            'notes',
            'issued_at',
            'issued_by_id',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class TransportCollectionSerializer(serializers.ModelSerializer):
    invoice_id = serializers.UUIDField(write_only=True)
    source_account_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = TransportCollection
        fields = [
            'id',
            'invoice_id',
            'source_account_id',
            'amount',
            'received_date',
            'method',
            'reference',
            'idempotency_key',
            'notes',
            'created_by_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class TransportCreditNoteSerializer(serializers.ModelSerializer):
    invoice_id = serializers.UUIDField(write_only=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = TransportCreditNote
        fields = [
            'id',
            'invoice_id',
            'credit_note_number',
            'credit_note_date',
            'amount',
            'taxable_amount',
            'cgst_amount',
            'sgst_amount',
            'igst_amount',
            'reason',
            'status',
            'created_by_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class TripDeliveryProofSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    document_id = serializers.UUIDField(write_only=True)
    created_by_id = serializers.UUIDField(source='captured_by_id', read_only=True)
    signed_by = serializers.CharField(source='receiver_name', max_length=160, allow_blank=True, required=False)
    created_at = serializers.DateTimeField(source='captured_at', read_only=True)

    class Meta:
        model = TripDeliveryProof
        fields = [
            'id',
            'trip_id',
            'document_id',
            'signed_by',
            'signed_at',
            'shortage',
            'shortage_qty',
            'damage',
            'damage_qty',
            'shortage_notes',
            'damage_notes',
            'created_by_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']
