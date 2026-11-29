from django.contrib import admin
from .models import (
    FleetVehicle, FleetVehicleDocument, FleetMaintenanceRecord, FleetMaintenanceWorkOrder,
    TyreBrand, TyreModel, Tyre, TyreRotation, TyreRetread, TyreRotationSchedule,
    PartCategory, SparePart, Workshop, WorkshopStock, StockMovement, StockAlert,
    Incident, IncidentAttachment, IncidentTimeline, RoadsideAssistanceVendor,
    FleetVehicleRegistration, FleetVehiclePerformance,
)

@admin.register(FleetVehicle)
class FleetVehicleAdmin(admin.ModelAdmin):
    list_display = ["registration_number", "tenant", "make_model", "vehicle_type", "powertrain_type", "status", "branch", "created_at"]
    list_filter = ["status", "powertrain_type", "tenant", "branch"]
    search_fields = ["registration_number", "normalized_registration", "make_model", "vehicle_type"]
    readonly_fields = ["created_at", "updated_at", "normalized_registration"]
    raw_id_fields = ["tenant", "branch", "registration_details"]


@admin.register(FleetVehicleDocument)
class FleetVehicleDocumentAdmin(admin.ModelAdmin):
    list_display = ["vehicle", "kind", "document_number", "issued_on", "expires_on", "uploaded_by"]
    list_filter = ["kind", "tenant"]
    search_fields = ["vehicle__registration_number", "document_number"]
    raw_id_fields = ["tenant", "branch", "vehicle", "document", "uploaded_by"]


@admin.register(FleetMaintenanceRecord)
class FleetMaintenanceRecordAdmin(admin.ModelAdmin):
    list_display = ["vehicle", "category", "service_date", "cost", "vendor", "next_due_date"]
    list_filter = ["category", "tenant"]
    search_fields = ["vehicle__registration_number", "description", "vendor"]
    raw_id_fields = ["tenant", "branch", "vehicle", "receipt", "created_by"]


@admin.register(FleetMaintenanceWorkOrder)
class FleetMaintenanceWorkOrderAdmin(admin.ModelAdmin):
    list_display = ["vehicle", "status", "due_odometer_km", "starts_at", "ends_at", "approved_by"]
    list_filter = ["status", "tenant"]
    search_fields = ["vehicle__registration_number", "description"]
    raw_id_fields = ["tenant", "branch", "vehicle", "source_service", "completed_service", "approved_by"]


@admin.register(TyreBrand)
class TyreBrandAdmin(admin.ModelAdmin):
    list_display = ["name", "manufacturer", "is_active", "tenant"]
    list_filter = ["is_active", "tenant"]
    search_fields = ["name", "manufacturer"]
    raw_id_fields = ["tenant"]


@admin.register(TyreModel)
class TyreModelAdmin(admin.ModelAdmin):
    list_display = ["brand", "name", "size", "is_active"]
    list_filter = ["is_active", "brand", "tenant"]
    search_fields = ["name", "size", "brand__name"]
    raw_id_fields = ["tenant", "brand"]


@admin.register(Tyre)
class TyreAdmin(admin.ModelAdmin):
    list_display = ["serial_number", "brand", "model", "vehicle", "status", "current_tread_depth_mm", "retread_count"]
    list_filter = ["status", "brand", "model", "tenant"]
    search_fields = ["serial_number", "brand__name", "model__name", "vehicle__registration_number"]
    raw_id_fields = ["tenant", "brand", "model", "vehicle"]


@admin.register(TyreRotation)
class TyreRotationAdmin(admin.ModelAdmin):
    list_display = ["vehicle", "rotation_date", "odometer_km", "performed_by"]
    list_filter = ["tenant"]
    search_fields = ["vehicle__registration_number"]
    raw_id_fields = ["tenant", "vehicle", "trip", "performed_by"]


@admin.register(TyreRetread)
class TyreRetreadAdmin(admin.ModelAdmin):
    list_display = ["tyre", "retread_date", "retread_number", "retread_cost", "retreader_name"]
    list_filter = ["tenant"]
    search_fields = ["tyre__serial_number", "retreader_name"]
    raw_id_fields = ["tenant", "tyre", "created_by"]


@admin.register(TyreRotationSchedule)
class TyreRotationScheduleAdmin(admin.ModelAdmin):
    list_display = ["name", "vehicle_type", "rotation_interval_km", "is_active"]
    list_filter = ["is_active", "vehicle_type", "tenant"]
    search_fields = ["name", "vehicle_type"]
    raw_id_fields = ["tenant"]


@admin.register(PartCategory)
class PartCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "parent", "is_active"]
    list_filter = ["is_active", "tenant"]
    search_fields = ["name", "description"]
    raw_id_fields = ["tenant", "parent"]


@admin.register(SparePart)
class SparePartAdmin(admin.ModelAdmin):
    list_display = ["part_number", "name", "category", "brand", "uom", "is_active", "is_critical"]
    list_filter = ["is_active", "is_critical", "category", "tenant"]
    search_fields = ["part_number", "oem_part_number", "name", "brand"]
    raw_id_fields = ["tenant", "category"]


@admin.register(Workshop)
class WorkshopAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "city", "state", "is_active"]
    list_filter = ["is_active", "tenant"]
    search_fields = ["name", "code", "city", "state"]
    raw_id_fields = ["tenant"]


@admin.register(WorkshopStock)
class WorkshopStockAdmin(admin.ModelAdmin):
    list_display = ["workshop", "part", "quantity_on_hand", "quantity_reserved", "available_quantity"]
    list_filter = ["tenant", "workshop"]
    search_fields = ["part__part_number", "part__name", "workshop__name"]
    raw_id_fields = ["tenant", "workshop", "part"]


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ["workshop", "part", "movement_type", "quantity", "unit_cost", "performed_by", "created_at"]
    list_filter = ["movement_type", "source_type", "tenant"]
    search_fields = ["part__part_number", "reference_number", "source_reference"]
    raw_id_fields = ["tenant", "workshop", "part", "performed_by"]


@admin.register(StockAlert)
class StockAlertAdmin(admin.ModelAdmin):
    list_display = ["workshop", "part", "alert_type", "status", "current_quantity", "threshold_quantity"]
    list_filter = ["alert_type", "status", "tenant"]
    search_fields = ["part__part_number", "workshop__name", "message"]
    raw_id_fields = ["tenant", "workshop", "part", "acknowledged_by"]


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ["incident_number", "incident_type", "severity", "status", "vehicle", "occurred_at"]
    list_filter = ["incident_type", "severity", "status", "tenant"]
    search_fields = ["incident_number", "vehicle__registration_number", "description"]
    raw_id_fields = ["tenant", "vehicle", "trip", "driver", "reported_by", "assigned_mechanic_vendor", "resolved_by"]


@admin.register(IncidentAttachment)
class IncidentAttachmentAdmin(admin.ModelAdmin):
    list_display = ["incident", "file_type", "description", "uploaded_by", "created_at"]
    list_filter = ["file_type", "tenant"]
    raw_id_fields = ["tenant", "incident", "uploaded_by"]


@admin.register(IncidentTimeline)
class IncidentTimelineAdmin(admin.ModelAdmin):
    list_display = ["incident", "event_type", "created_by", "created_at"]
    list_filter = ["tenant"]
    raw_id_fields = ["tenant", "incident", "created_by"]


@admin.register(RoadsideAssistanceVendor)
class RoadsideAssistanceVendorAdmin(admin.ModelAdmin):
    list_display = ["vendor", "service_radius_km", "available_24x7", "response_time_sla_minutes", "is_active"]
    list_filter = ["is_active", "available_24x7", "tenant"]
    raw_id_fields = ["tenant", "vendor"]


@admin.register(FleetVehicleRegistration)
class FleetVehicleRegistrationAdmin(admin.ModelAdmin):
    list_display = ["vehicle", "registration_number", "registration_expiry", "ownership_type", "fastag_id"]
    list_filter = ["ownership_type", "tenant", "branch"]
    search_fields = ["registration_number", "fastag_id", "vehicle__registration_number"]
    raw_id_fields = ["tenant", "branch", "vehicle", "created_by"]


@admin.register(FleetVehiclePerformance)
class FleetVehiclePerformanceAdmin(admin.ModelAdmin):
    list_display = ["vehicle", "period", "period_start", "total_km", "utilization_pct", "profit"]
    list_filter = ["period", "tenant", "branch"]
    search_fields = ["vehicle__registration_number"]
    raw_id_fields = ["tenant", "branch", "vehicle"]