from django.contrib import admin

from .models import (
    ClaimDocument,
    ClaimSettlement,
    InsuranceBroker,
    InsuranceClaim,
    InsurancePolicy,
    InsurancePremiumPayment,
    InsuranceRenewal,
)


@admin.register(InsurancePolicy)
class InsurancePolicyAdmin(admin.ModelAdmin):
    list_display = [
        'policy_number',
        'policy_type',
        'insurer_name',
        'vehicle',
        'status',
        'start_date',
        'end_date',
        'total_premium',
    ]
    list_filter = ['policy_type', 'status', 'tenant']
    search_fields = ['policy_number', 'insurer_name', 'vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle', 'driver', 'policy_document', 'cancelled_by', 'created_by']


@admin.register(InsuranceClaim)
class InsuranceClaimAdmin(admin.ModelAdmin):
    list_display = [
        'claim_number',
        'policy',
        'claim_type',
        'vehicle',
        'status',
        'incident_date',
        'claim_amount',
        'approved_amount',
    ]
    list_filter = ['claim_type', 'status', 'priority', 'tenant']
    search_fields = ['claim_number', 'insurer_claim_number', 'vehicle__registration_number', 'incident_location']
    raw_id_fields = [
        'tenant',
        'policy',
        'vehicle',
        'driver',
        'trip',
        'survey_report',
        'dispute_resolved_by',
        'created_by',
    ]


@admin.register(ClaimDocument)
class ClaimDocumentAdmin(admin.ModelAdmin):
    list_display = ['claim', 'document_type', 'document', 'is_mandatory', 'uploaded_by', 'uploaded_at']
    list_filter = ['document_type', 'is_mandatory', 'tenant']
    search_fields = ['claim__claim_number']
    raw_id_fields = ['tenant', 'claim', 'document', 'uploaded_by']


@admin.register(ClaimSettlement)
class ClaimSettlementAdmin(admin.ModelAdmin):
    list_display = ['settlement_number', 'claim', 'settlement_type', 'amount', 'net_amount', 'status', 'paid_at']
    list_filter = ['settlement_type', 'status', 'tenant']
    search_fields = ['settlement_number', 'claim__claim_number', 'payment_reference', 'utr_number']
    raw_id_fields = ['tenant', 'claim', 'approved_by', 'paid_by', 'created_by']


@admin.register(InsurancePremiumPayment)
class InsurancePremiumPaymentAdmin(admin.ModelAdmin):
    list_display = ['policy', 'installment_number', 'due_date', 'amount_due', 'amount_paid', 'status', 'paid_at']
    list_filter = ['status', 'tenant']
    search_fields = ['policy__policy_number', 'payment_reference', 'utr_number']
    raw_id_fields = ['tenant', 'policy', 'receipt_document', 'paid_by', 'created_by']


@admin.register(InsuranceRenewal)
class InsuranceRenewalAdmin(admin.ModelAdmin):
    list_display = ['renewal_number', 'policy', 'renewal_due_date', 'status', 'quoted_premium', 'decided_by']
    list_filter = ['status', 'tenant']
    search_fields = ['renewal_number', 'policy__policy_number', 'insurer_quotation_ref']
    raw_id_fields = ['tenant', 'policy', 'quotation_document', 'decided_by', 'renewed_policy', 'created_by']


@admin.register(InsuranceBroker)
class InsuranceBrokerAdmin(admin.ModelAdmin):
    list_display = ['name', 'contact_person', 'phone', 'email', 'license_number', 'commission_rate', 'is_active']
    list_filter = ['is_active', 'tenant']
    search_fields = ['name', 'contact_person', 'license_number']
    raw_id_fields = ['tenant', 'created_by']
