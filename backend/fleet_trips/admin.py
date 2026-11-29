from django.contrib import admin
from .models import (
    FleetTrip, FleetTripManifestItem, FleetTripStop,
    FleetDriverSchedule, FleetResourceReservation,
    FleetDispatchPlan, FleetDispatchRouteAttempt,
    ReturnLoadOffer, ShipmentAccessLink, ShipmentNotice,
    FleetTripLocation, FleetTripLocationSample, FleetTripReschedule,
)

@admin.register(FleetTrip)
class FleetTripAdmin(admin.ModelAdmin):
    list_display = ["trip_number", "tenant", "vehicle", "driver", "status", "starts_at", "created_at"]
    list_filter = ["status", "tenant", "load_state"]
    search_fields = ["trip_number", "vehicle__registration_number", "driver__name"]
    readonly_fields = ["created_at", "updated_at"]
    raw_id_fields = ["tenant", "branch", "vehicle", "driver", "transport_order", "delivery_proof", "submitted_by", "reviewed_by", "created_by"]

@admin.register(FleetTripManifestItem)
class FleetTripManifestItemAdmin(admin.ModelAdmin):
    list_display = ["trip", "order", "quantity", "load_unit", "status"]
    list_filter = ["status", "tenant"]
    search_fields = ["trip__trip_number", "order__order_number"]
    raw_id_fields = ["tenant", "trip", "order"]

@admin.register(FleetTripStop)
class FleetTripStopAdmin(admin.ModelAdmin):
    list_display = ["trip", "sequence", "kind", "address", "status"]
    list_filter = ["kind", "status", "tenant"]
    search_fields = ["trip__trip_number", "address"]
    raw_id_fields = ["tenant", "trip", "order"]

@admin.register(FleetDriverSchedule)
class FleetDriverScheduleAdmin(admin.ModelAdmin):
    list_display = ["driver", "kind", "starts_at", "ends_at", "active"]
    list_filter = ["kind", "active", "tenant"]
    search_fields = ["driver__name"]
    raw_id_fields = ["tenant", "driver", "created_by"]

@admin.register(FleetResourceReservation)
class FleetResourceReservationAdmin(admin.ModelAdmin):
    list_display = ["trip", "vehicle", "driver", "starts_at", "ends_at", "released_at"]
    list_filter = ["tenant"]
    raw_id_fields = ["tenant", "trip", "vehicle", "driver"]

@admin.register(FleetDispatchPlan)
class FleetDispatchPlanAdmin(admin.ModelAdmin):
    list_display = ["request_key", "status", "starts_at", "expires_at", "confirmed_trip"]
    list_filter = ["status", "tenant"]
    raw_id_fields = ["tenant", "confirmed_trip", "created_by", "confirmed_by"]

@admin.register(FleetDispatchRouteAttempt)
class FleetDispatchRouteAttemptAdmin(admin.ModelAdmin):
    list_display = ["plan", "assignment_index", "status", "requested_at"]
    list_filter = ["status", "tenant"]
    raw_id_fields = ["tenant", "plan"]

@admin.register(ReturnLoadOffer)
class ReturnLoadOfferAdmin(admin.ModelAdmin):
    list_display = ["source_trip", "order", "status", "proposed_amount", "offered_by"]
    list_filter = ["status", "tenant"]
    search_fields = ["source_trip__trip_number", "order__order_number"]
    raw_id_fields = ["tenant", "source_trip", "order", "trip", "offered_by", "accepted_by"]

@admin.register(ShipmentAccessLink)
class ShipmentAccessLinkAdmin(admin.ModelAdmin):
    list_display = ["trip", "token_hash", "notify_email", "expires_at", "revoked_at"]
    list_filter = ["tenant"]
    raw_id_fields = ["tenant", "trip", "created_by"]

@admin.register(ShipmentNotice)
class ShipmentNoticeAdmin(admin.ModelAdmin):
    list_display = ["link", "event_key", "channel", "status", "attempts"]
    list_filter = ["status", "channel"]
    raw_id_fields = ["link"]

@admin.register(FleetTripLocation)
class FleetTripLocationAdmin(admin.ModelAdmin):
    list_display = ["trip", "source_provider", "latitude", "longitude", "captured_at"]
    list_filter = ["source_provider", "tenant"]
    raw_id_fields = ["tenant", "trip", "reported_by"]

@admin.register(FleetTripLocationSample)
class FleetTripLocationSampleAdmin(admin.ModelAdmin):
    list_display = ["trip", "source_provider", "latitude", "longitude", "captured_at"]
    list_filter = ["source_provider", "tenant"]
    raw_id_fields = ["tenant", "trip", "reported_by"]

@admin.register(FleetTripReschedule)
class FleetTripRescheduleAdmin(admin.ModelAdmin):
    list_display = ["trip", "reason", "status", "original_start", "new_start", "requested_by"]
    list_filter = ["reason", "status", "tenant"]
    search_fields = ["trip__trip_number"]
    raw_id_fields = ["tenant", "branch", "trip", "requested_by", "approved_by"]