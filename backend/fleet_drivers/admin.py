from django.contrib import admin
from .models import (
    FleetDriver, DriverLeave, DriverRestPeriod, FleetDriverSchedule,
    DriverSalaryRecord, DriverExpenseSettlement, DriverSalaryPayment,
    DriverSalaryAdjustment, DriverAdvance, DriverAdvanceRecovery,
    DriverPayPolicy, DriverTripEarning, DriverSafetyEvent, DriverScoreCard,
    DriverBonus, FleetDriverViolation, FleetDriverAttendance,
    FleetDispatchChecklist, FleetDispatchChecklistTemplate, FleetDispatchChecklistItem,
    FleetTripReschedule, FleetDispatchException,
)


@admin.register(FleetDriver)
class FleetDriverAdmin(admin.ModelAdmin):
    list_display = ["name", "tenant", "contact_phone", "status", "licence_expires_on", "medical_expires_on", "branch", "created_at"]
    list_filter = ["status", "licence_class", "tenant", "branch"]
    search_fields = ["name", "contact_phone", "reference_code", "licence_number", "employee_id"]
    readonly_fields = ["created_at", "updated_at", "compliance_status"]
    raw_id_fields = ["tenant", "branch", "user", "assigned_vehicle", "assigned_branch"]


@admin.register(DriverLeave)
class DriverLeaveAdmin(admin.ModelAdmin):
    list_display = ["driver", "leave_type", "starts_on", "ends_on", "total_days", "status", "applied_by"]
    list_filter = ["leave_type", "status", "tenant"]
    search_fields = ["driver__name", "reason"]
    raw_id_fields = ["tenant", "driver", "applied_by", "approved_by", "replacement_driver", "attachment"]


@admin.register(DriverRestPeriod)
class DriverRestPeriodAdmin(admin.ModelAdmin):
    list_display = ["driver", "rest_type", "starts_at", "ends_at", "required_hours", "actual_hours", "status"]
    list_filter = ["rest_type", "status", "tenant"]
    search_fields = ["driver__name"]
    raw_id_fields = ["tenant", "driver", "trip", "created_by"]


@admin.register(FleetDriverSchedule)
class FleetDriverScheduleAdmin(admin.ModelAdmin):
    list_display = ["driver", "kind", "starts_at", "ends_at", "active"]
    list_filter = ["kind", "active", "tenant"]
    search_fields = ["driver__name"]
    raw_id_fields = ["tenant", "driver", "created_by"]


@admin.register(DriverSalaryRecord)
class DriverSalaryRecordAdmin(admin.ModelAdmin):
    list_display = ["driver", "period_start", "settlement_number", "salary_amount", "status"]
    list_filter = ["status", "tenant"]
    search_fields = ["driver__name"]
    raw_id_fields = ["tenant", "driver", "submitted_by", "approved_by", "created_by"]


@admin.register(DriverExpenseSettlement)
class DriverExpenseSettlementAdmin(admin.ModelAdmin):
    list_display = ["salary_record", "expense", "amount"]
    list_filter = ["tenant"]
    raw_id_fields = ["tenant", "salary_record", "expense"]


@admin.register(DriverSalaryPayment)
class DriverSalaryPaymentAdmin(admin.ModelAdmin):
    list_display = ["salary_record", "amount", "payment_date", "payment_reference"]
    list_filter = ["tenant"]
    search_fields = ["salary_record__driver__name", "payment_reference"]
    raw_id_fields = ["tenant", "salary_record", "created_by"]


@admin.register(DriverSalaryAdjustment)
class DriverSalaryAdjustmentAdmin(admin.ModelAdmin):
    list_display = ["salary_record", "kind", "category", "amount", "status", "adjustment_date"]
    list_filter = ["kind", "status", "tenant"]
    search_fields = ["salary_record__driver__name", "reason"]
    raw_id_fields = ["tenant", "salary_record", "evidence", "original_payment", "submitted_by", "approved_by"]


@admin.register(DriverAdvance)
class DriverAdvanceAdmin(admin.ModelAdmin):
    list_display = ["driver", "amount", "status", "given_date", "reference"]
    list_filter = ["status", "tenant"]
    search_fields = ["driver__name", "reference"]
    raw_id_fields = ["tenant", "driver", "created_by"]


@admin.register(DriverAdvanceRecovery)
class DriverAdvanceRecoveryAdmin(admin.ModelAdmin):
    list_display = ["advance", "salary_record", "amount"]
    list_filter = ["tenant"]
    raw_id_fields = ["tenant", "advance", "salary_record", "created_by"]


@admin.register(DriverPayPolicy)
class DriverPayPolicyAdmin(admin.ModelAdmin):
    list_display = ["driver", "basis", "rate", "effective_from", "effective_to"]
    list_filter = ["basis", "tenant"]
    search_fields = ["driver__name"]
    raw_id_fields = ["tenant", "driver", "created_by"]


@admin.register(DriverTripEarning)
class DriverTripEarningAdmin(admin.ModelAdmin):
    list_display = ["driver", "trip", "basis", "trip_date", "units", "rate_snapshot", "amount"]
    list_filter = ["basis", "tenant"]
    search_fields = ["driver__name", "trip__trip_number"]
    raw_id_fields = ["tenant", "driver", "trip", "policy", "salary_record"]


@admin.register(DriverSafetyEvent)
class DriverSafetyEventAdmin(admin.ModelAdmin):
    list_display = ["driver", "event_type", "severity", "occurred_at", "speed_kmph"]
    list_filter = ["event_type", "severity", "source", "tenant"]
    search_fields = ["driver__name", "vehicle__registration_number"]
    raw_id_fields = ["tenant", "driver", "trip", "vehicle"]


@admin.register(DriverScoreCard)
class DriverScoreCardAdmin(admin.ModelAdmin):
    list_display = ["driver", "period", "period_start", "overall_score", "rating", "safety_score"]
    list_filter = ["period", "rating", "tenant"]
    search_fields = ["driver__name"]
    raw_id_fields = ["tenant", "driver", "calculated_by"]


@admin.register(DriverBonus)
class DriverBonusAdmin(admin.ModelAdmin):
    list_display = ["driver", "bonus_type", "amount", "status", "scorecard"]
    list_filter = ["status", "tenant"]
    search_fields = ["driver__name"]
    raw_id_fields = ["tenant", "driver", "scorecard", "approved_by"]


@admin.register(FleetDriverViolation)
class FleetDriverViolationAdmin(admin.ModelAdmin):
    list_display = ["driver", "violation_type", "severity", "status", "occurred_at"]
    list_filter = ["violation_type", "severity", "status", "tenant", "branch"]
    search_fields = ["driver__name", "description", "police_report_number"]
    raw_id_fields = ["tenant", "branch", "driver", "vehicle", "trip", "reported_by", "resolved_by"]


@admin.register(FleetDriverAttendance)
class FleetDriverAttendanceAdmin(admin.ModelAdmin):
    list_display = ["driver", "date", "status", "check_in_time", "check_out_time"]
    list_filter = ["status", "tenant", "branch"]
    search_fields = ["driver__name"]
    raw_id_fields = ["tenant", "branch", "driver", "leave", "recorded_by"]


@admin.register(FleetDispatchChecklist)
class FleetDispatchChecklistAdmin(admin.ModelAdmin):
    list_display = ["trip", "dispatch_plan", "status", "verified_by", "verified_at"]
    list_filter = ["status", "tenant", "branch"]
    search_fields = ["trip__trip_number", "dispatch_plan__request_key"]
    raw_id_fields = ["tenant", "branch", "dispatch_plan", "trip", "template", "verified_by"]


@admin.register(FleetDispatchChecklistTemplate)
class FleetDispatchChecklistTemplateAdmin(admin.ModelAdmin):
    list_display = ["name", "is_active", "created_by"]
    list_filter = ["is_active", "tenant"]
    search_fields = ["name"]
    raw_id_fields = ["tenant", "created_by"]


@admin.register(FleetDispatchChecklistItem)
class FleetDispatchChecklistItemAdmin(admin.ModelAdmin):
    list_display = ["checklist", "template_item_id", "text", "required", "completed"]
    list_filter = ["completed", "tenant"]
    raw_id_fields = ["tenant", "checklist", "completed_by"]


@admin.register(FleetTripReschedule)
class FleetTripRescheduleAdmin(admin.ModelAdmin):
    list_display = ["trip", "reason", "status", "original_start", "new_start", "requested_by"]
    list_filter = ["reason", "status", "tenant", "branch"]
    search_fields = ["trip__trip_number"]
    raw_id_fields = ["tenant", "branch", "trip", "requested_by", "approved_by"]


@admin.register(FleetDispatchException)
class FleetDispatchExceptionAdmin(admin.ModelAdmin):
    list_display = ["trip", "exception_type", "severity", "status", "occurred_at"]
    list_filter = ["exception_type", "severity", "status", "tenant", "branch"]
    search_fields = ["trip__trip_number", "driver__name", "description"]
    raw_id_fields = ["tenant", "branch", "trip", "driver", "vehicle", "acknowledged_by", "resolved_by"]