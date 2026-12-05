from django.urls import path

from .views import (
    DispatchChecklistActionView,
    DispatchChecklistTemplateView,
    DispatchChecklistView,
    DispatchExceptionActionView,
    DispatchExceptionView,
    DriverAdvanceRecoveryView,
    DriverAdvanceView,
    DriverAnalyticsView,
    DriverAttendanceView,
    DriverBonusActionView,
    DriverBonusView,
    DriverCollection,
    DriverDetail,
    DriverLeaveActionView,
    DriverLeaveView,
    DriverPayPolicyView,
    DriverRestPeriodView,
    DriverSafetyEventView,
    DriverSalaryAdjustmentActionView,
    DriverSalaryAdjustmentView,
    DriverSalaryPaymentView,
    DriverSalaryRecordActionView,
    DriverSalaryRecordView,
    DriverScheduleView,
    DriverScoreCardBulkCalculateView,
    DriverScoreCardView,
    DriverTripEarningView,
    DriverViolationActionView,
    DriverViolationView,
    TripRescheduleActionView,
    TripRescheduleView,
)

urlpatterns = [
    # Driver CRUD
    path('drivers', DriverCollection.as_view(), name='driver-list'),
    path('drivers/<uuid:driver_id>', DriverDetail.as_view(), name='driver-detail'),
    # Driver leaves
    path('drivers/leaves', DriverLeaveView.as_view(), name='driver-leaves'),
    path('drivers/leaves/<uuid:leave_id>/<str:action>', DriverLeaveActionView.as_view(), name='driver-leave-action'),
    # Driver rest periods
    path('drivers/rest-periods', DriverRestPeriodView.as_view(), name='driver-rest-periods'),
    # Driver schedules
    path('drivers/schedules', DriverScheduleView.as_view(), name='driver-schedules'),
    # Payroll
    path('drivers/salary-records', DriverSalaryRecordView.as_view(), name='driver-salary-records'),
    path(
        'drivers/salary-records/<uuid:record_id>/<str:action>',
        DriverSalaryRecordActionView.as_view(),
        name='driver-salary-record-action',
    ),
    path('drivers/salary-payments', DriverSalaryPaymentView.as_view(), name='driver-salary-payments'),
    path('drivers/salary-adjustments', DriverSalaryAdjustmentView.as_view(), name='driver-salary-adjustments'),
    path(
        'drivers/salary-adjustments/<uuid:adjustment_id>/<str:action>',
        DriverSalaryAdjustmentActionView.as_view(),
        name='driver-salary-adjustment-action',
    ),
    path('drivers/advances', DriverAdvanceView.as_view(), name='driver-advances'),
    path('drivers/advances/recoveries', DriverAdvanceRecoveryView.as_view(), name='driver-advance-recoveries'),
    path('drivers/pay-policies', DriverPayPolicyView.as_view(), name='driver-pay-policies'),
    path('drivers/trip-earnings', DriverTripEarningView.as_view(), name='driver-trip-earnings'),
    # Safety
    path('drivers/safety-events', DriverSafetyEventView.as_view(), name='driver-safety-events'),
    path('drivers/scorecards', DriverScoreCardView.as_view(), name='driver-scorecards'),
    path(
        'drivers/scorecards/bulk-calculate',
        DriverScoreCardBulkCalculateView.as_view(),
        name='driver-scorecards-bulk-calculate',
    ),
    path('drivers/bonuses', DriverBonusView.as_view(), name='driver-bonuses'),
    path('drivers/bonuses/<uuid:bonus_id>/<str:action>', DriverBonusActionView.as_view(), name='driver-bonus-action'),
    # Violations & Attendance
    path('drivers/violations', DriverViolationView.as_view(), name='driver-violations'),
    path(
        'drivers/violations/<uuid:violation_id>/<str:action>',
        DriverViolationActionView.as_view(),
        name='driver-violation-action',
    ),
    path('drivers/attendance', DriverAttendanceView.as_view(), name='driver-attendance'),
    # Dispatch Checklists
    path('dispatch-checklists', DispatchChecklistView.as_view(), name='dispatch-checklists'),
    path(
        'dispatch-checklists/<uuid:checklist_id>/<str:action>',
        DispatchChecklistActionView.as_view(),
        name='dispatch-checklist-action',
    ),
    path('dispatch-checklist-templates', DispatchChecklistTemplateView.as_view(), name='dispatch-checklist-templates'),
    # Trip Reschedules
    path('trip-reschedules', TripRescheduleView.as_view(), name='trip-reschedules'),
    path(
        'trip-reschedules/<uuid:reschedule_id>/<str:action>',
        TripRescheduleActionView.as_view(),
        name='trip-reschedule-action',
    ),
    # Dispatch Exceptions
    path('dispatch-exceptions', DispatchExceptionView.as_view(), name='dispatch-exceptions'),
    path(
        'dispatch-exceptions/<uuid:exception_id>/<str:action>',
        DispatchExceptionActionView.as_view(),
        name='dispatch-exception-action',
    ),
    # Analytics
    path('drivers/analytics', DriverAnalyticsView.as_view(), name='driver-analytics'),
]
