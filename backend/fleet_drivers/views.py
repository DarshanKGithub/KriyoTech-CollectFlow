from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from fleet_trips.models import FleetTripReschedule
from tenants.models import Branch

from .models import (
    DriverAdvance,
    DriverBonus,
    DriverExpenseSettlement,
    DriverLeave,
    DriverPayPolicy,
    DriverRestPeriod,
    DriverSafetyEvent,
    DriverSafetyEventType,
    DriverSalaryAdjustment,
    DriverSalaryPayment,
    DriverSalaryRecord,
    DriverScoreCard,
    DriverTripEarning,
    FleetDispatchChecklist,
    FleetDispatchChecklistTemplate,
    FleetDispatchException,
    FleetDriver,
    FleetDriverAttendance,
    FleetDriverSchedule,
    FleetDriverViolation,
)
from .serializers import (
    DriverAdvanceRecoverySerializer,
    DriverAdvanceSerializer,
    DriverBonusSerializer,
    DriverLeaveSerializer,
    DriverPayPolicySerializer,
    DriverRestPeriodSerializer,
    DriverSafetyEventSerializer,
    DriverSalaryAdjustmentSerializer,
    DriverSalaryPaymentSerializer,
    DriverSalaryRecordSerializer,
    DriverScoreCardSerializer,
    DriverTripEarningSerializer,
    FleetDispatchChecklistSerializer,
    FleetDispatchChecklistTemplateSerializer,
    FleetDispatchExceptionSerializer,
    FleetDriverAttendanceSerializer,
    FleetDriverScheduleSerializer,
    FleetDriverSerializer,
    FleetDriverViolationSerializer,
    FleetTripRescheduleSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER}
REVIEW_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}


def audit(request, action, obj, meta=None):
    """Audit logging placeholder"""
    pass


def default_branch_for(tenant):
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# DRIVER CRUD
# =============================================================================


class DriverCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        drivers = (
            FleetDriver.objects.filter(tenant=request.tenant)
            .select_related('branch', 'user', 'assigned_vehicle')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            drivers = drivers.filter(status=status_filter)

        branch_id = request.query_params.get('branch_id')
        if branch_id:
            drivers = drivers.filter(branch_id=branch_id)

        search = request.query_params.get('search')
        if search:
            drivers = drivers.filter(
                Q(name__icontains=search) | Q(contact_phone__icontains=search) | Q(reference_code__icontains=search)
            )

        return Response(FleetDriverSerializer(drivers, many=True, context={'tenant': request.tenant}).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetDriverSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        driver = serializer.save(tenant=request.tenant)

        audit(request, 'FLEET_DRIVER_CREATED', driver)
        return Response(FleetDriverSerializer(driver, context={'tenant': request.tenant}).data, status=201)


class DriverDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, driver_id):
        driver = get_object_or_404(
            FleetDriver.objects.select_related('branch', 'user', 'assigned_vehicle'),
            tenant=request.tenant,
            id=driver_id,
        )
        return Response(FleetDriverSerializer(driver, context={'tenant': request.tenant}).data)

    @transaction.atomic
    def patch(self, request, driver_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        driver = get_object_or_404(FleetDriver.objects.select_for_update(), tenant=request.tenant, id=driver_id)
        serializer = FleetDriverSerializer(driver, data=request.data, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        driver = serializer.save()

        audit(request, 'FLEET_DRIVER_UPDATED', driver)
        return Response(FleetDriverSerializer(driver, context={'tenant': request.tenant}).data)

    @transaction.atomic
    def delete(self, request, driver_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete drivers'}, status=403)

        driver = get_object_or_404(FleetDriver, tenant=request.tenant, id=driver_id)

        # Check for active assignments
        from fleet_trips.models import FleetTrip

        active_trips = FleetTrip.objects.filter(
            tenant=request.tenant, driver=driver, status__in=['DRAFT', 'IN_PROGRESS', 'SUBMITTED']
        ).exists()
        if active_trips:
            return Response({'error': 'Driver has active trips. Complete or reassign them first.'}, status=409)

        audit(request, 'FLEET_DRIVER_DELETED', driver, {'name': driver.name})
        driver.delete()
        return Response(status=204)


class DriverLeaveView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        leaves = (
            DriverLeave.objects.filter(tenant=request.tenant)
            .select_related('driver', 'applied_by', 'approved_by', 'replacement_driver', 'attachment')
            .order_by('-applied_at')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            leaves = leaves.filter(driver_id=driver_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            leaves = leaves.filter(status=status_filter)

        return Response(DriverLeaveSerializer(leaves, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = DriverLeaveSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, applied_by=request.user)
        return Response(serializer.data, status=201)


class DriverLeaveActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, leave_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        leave = get_object_or_404(DriverLeave.objects.select_for_update(), tenant=request.tenant, id=leave_id)

        if action == 'approve':
            if leave.status != DriverLeave.Status.PENDING:
                return Response({'error': 'Only pending leaves can be approved'}, status=409)
            leave.status = DriverLeave.Status.APPROVED
            leave.approved_by = request.user
            leave.approved_at = timezone.now()
            leave.save(update_fields=['status', 'approved_by', 'approved_at'])

        elif action == 'reject':
            if leave.status != DriverLeave.Status.PENDING:
                return Response({'error': 'Only pending leaves can be rejected'}, status=409)
            leave.status = DriverLeave.Status.REJECTED
            leave.rejection_reason = request.data.get('reason', '')
            leave.save(update_fields=['status', 'rejection_reason'])

        elif action == 'cancel':
            if leave.status in [DriverLeave.Status.APPROVED, DriverLeave.Status.REJECTED]:
                return Response({'error': 'Cannot cancel processed leave'}, status=409)
            leave.status = DriverLeave.Status.CANCELLED
            leave.save(update_fields=['status'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        audit(request, f'FLEET_DRIVER_LEAVE_{action.upper()}', leave)
        return Response(DriverLeaveSerializer(leave).data)


class DriverRestPeriodView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        periods = (
            DriverRestPeriod.objects.filter(tenant=request.tenant)
            .select_related('driver', 'trip', 'created_by')
            .order_by('-starts_at')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            periods = periods.filter(driver_id=driver_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            periods = periods.filter(status=status_filter)

        return Response(DriverRestPeriodSerializer(periods, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = DriverRestPeriodSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class DriverScheduleView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        schedules = (
            FleetDriverSchedule.objects.filter(tenant=request.tenant, active=True)
            .select_related('driver')
            .order_by('starts_at')
        )
        driver_id = request.query_params.get('driver_id')
        if driver_id:
            schedules = schedules.filter(driver_id=driver_id)
        return Response(FleetDriverScheduleSerializer(schedules, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetDriverScheduleSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


# =============================================================================
# PAYROLL
# =============================================================================


class DriverSalaryRecordView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        records = (
            DriverSalaryRecord.objects.filter(tenant=request.tenant)
            .select_related('driver', 'submitted_by', 'approved_by')
            .order_by('-period_start')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            records = records.filter(driver_id=driver_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            records = records.filter(status=status_filter)

        period_start = request.query_params.get('period_start')
        if period_start:
            records = records.filter(period_start=period_start)

        return Response(DriverSalaryRecordSerializer(records, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = DriverSalaryRecordSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class DriverSalaryRecordActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, record_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        record = get_object_or_404(DriverSalaryRecord.objects.select_for_update(), tenant=request.tenant, id=record_id)

        if action == 'submit':
            if record.status != DriverSalaryRecord.Status.DRAFT:
                return Response({'error': 'Only draft records can be submitted'}, status=409)
            record.status = DriverSalaryRecord.Status.SUBMITTED
            record.submitted_by = request.user
            record.submitted_at = timezone.now()
            record.save(update_fields=['status', 'submitted_by', 'submitted_at'])

        elif action == 'approve':
            if record.status != DriverSalaryRecord.Status.SUBMITTED:
                return Response({'error': 'Only submitted records can be approved'}, status=409)
            record.status = DriverSalaryRecord.Status.APPROVED
            record.approved_by = request.user
            record.approved_at = timezone.now()
            record.save(update_fields=['status', 'approved_by', 'approved_at'])

            # Create expense settlements for approved trip expenses
            from fleet.models import TripExpenseLine

            approved_expenses = TripExpenseLine.objects.filter(
                trip__driver=record.driver,
                trip__delivery_at__gte=record.period_start,
                trip__delivery_at__lt=record.period_start.replace(day=28) + timedelta(days=4),
                status=TripExpenseLine.ReviewStatus.APPROVED,
            )
            for expense in approved_expenses:
                DriverExpenseSettlement.objects.get_or_create(
                    tenant=request.tenant, salary_record=record, expense=expense, defaults={'amount': expense.amount}
                )

        elif action == 'reject':
            if record.status != DriverSalaryRecord.Status.SUBMITTED:
                return Response({'error': 'Only submitted records can be rejected'}, status=409)
            record.status = DriverSalaryRecord.Status.REJECTED
            record.review_note = request.data.get('reason', '')
            record.save(update_fields=['status', 'review_note'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        audit(request, f'FLEET_DRIVER_SALARY_{action.upper()}', record)
        return Response(DriverSalaryRecordSerializer(record).data)


class DriverSalaryPaymentView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        payments = (
            DriverSalaryPayment.objects.filter(tenant=request.tenant)
            .select_related('salary_record', 'salary_record__driver', 'created_by')
            .order_by('-payment_date')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            payments = payments.filter(salary_record__driver_id=driver_id)

        return Response(DriverSalaryPaymentSerializer(payments, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = DriverSalaryPaymentSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class DriverSalaryAdjustmentView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        adjustments = (
            DriverSalaryAdjustment.objects.filter(tenant=request.tenant)
            .select_related('salary_record', 'evidence', 'original_payment', 'submitted_by', 'approved_by')
            .order_by('-adjustment_date')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            adjustments = adjustments.filter(status=status_filter)

        return Response(DriverSalaryAdjustmentSerializer(adjustments, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = DriverSalaryAdjustmentSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, submitted_by=request.user)
        return Response(serializer.data, status=201)


class DriverSalaryAdjustmentActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, adjustment_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        adjustment = get_object_or_404(
            DriverSalaryAdjustment.objects.select_for_update(), tenant=request.tenant, id=adjustment_id
        )

        if action == 'approve':
            if adjustment.status != DriverSalaryAdjustment.Status.SUBMITTED:
                return Response({'error': 'Only submitted adjustments can be approved'}, status=409)
            adjustment.status = DriverSalaryAdjustment.Status.APPROVED
            adjustment.approved_by = request.user
            adjustment.reviewed_at = timezone.now()
            adjustment.save(update_fields=['status', 'approved_by', 'reviewed_at'])

        elif action == 'reject':
            if adjustment.status != DriverSalaryAdjustment.Status.SUBMITTED:
                return Response({'error': 'Only submitted adjustments can be rejected'}, status=409)
            adjustment.status = DriverSalaryAdjustment.Status.REJECTED
            adjustment.review_note = request.data.get('reason', '')
            adjustment.save(update_fields=['status', 'review_note'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        audit(request, f'FLEET_DRIVER_ADJUSTMENT_{action.upper()}', adjustment)
        return Response(DriverSalaryAdjustmentSerializer(adjustment).data)


class DriverAdvanceView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        advances = (
            DriverAdvance.objects.filter(tenant=request.tenant)
            .select_related('driver', 'created_by')
            .order_by('-given_date')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            advances = advances.filter(driver_id=driver_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            advances = advances.filter(status=status_filter)

        return Response(DriverAdvanceSerializer(advances, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = DriverAdvanceSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class DriverAdvanceRecoveryView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = DriverAdvanceRecoverySerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class DriverPayPolicyView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        policies = (
            DriverPayPolicy.objects.filter(tenant=request.tenant)
            .select_related('driver', 'created_by')
            .order_by('-effective_from')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            policies = policies.filter(driver_id=driver_id)

        return Response(DriverPayPolicySerializer(policies, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = DriverPayPolicySerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class DriverTripEarningView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        earnings = (
            DriverTripEarning.objects.filter(tenant=request.tenant)
            .select_related('driver', 'trip', 'policy', 'salary_record')
            .order_by('-trip_date')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            earnings = earnings.filter(driver_id=driver_id)

        return Response(DriverTripEarningSerializer(earnings, many=True).data)


# =============================================================================
# SAFETY & SCORECARDS
# =============================================================================


class DriverSafetyEventView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        events = (
            DriverSafetyEvent.objects.filter(tenant=request.tenant)
            .select_related('driver', 'trip', 'vehicle')
            .order_by('-occurred_at')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            events = events.filter(driver_id=driver_id)

        event_type = request.query_params.get('event_type')
        if event_type:
            events = events.filter(event_type=event_type)

        return Response(DriverSafetyEventSerializer(events, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = DriverSafetyEventSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class DriverScoreCardView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        scorecards = (
            DriverScoreCard.objects.filter(tenant=request.tenant)
            .select_related('driver', 'calculated_by')
            .order_by('-period_start')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            scorecards = scorecards.filter(driver_id=driver_id)

        period = request.query_params.get('period')
        if period:
            scorecards = scorecards.filter(period=period)

        return Response(DriverScoreCardSerializer(scorecards, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = DriverScoreCardSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, calculated_by=request.user)
        return Response(serializer.data, status=201)


class DriverScoreCardBulkCalculateView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        period = request.data.get('period', 'MONTHLY')
        period_start = request.data.get('period_start')
        period_end = request.data.get('period_end')

        if not period_start or not period_end:
            return Response({'error': 'period_start and period_end required'}, status=400)

        drivers = FleetDriver.objects.filter(tenant=request.tenant, status=FleetDriver.Status.ACTIVE)

        created = []
        for driver in drivers:
            # Calculate safety metrics
            safety_events = DriverSafetyEvent.objects.filter(
                tenant=request.tenant, driver=driver, occurred_at__gte=period_start, occurred_at__lte=period_end
            )

            harsh_braking = safety_events.filter(event_type=DriverSafetyEventType.HARSH_BRAKING).count()
            harsh_accel = safety_events.filter(event_type=DriverSafetyEventType.HARSH_ACCELERATION).count()
            over_speed = safety_events.filter(event_type=DriverSafetyEventType.OVER_SPEEDING).count()
            sharp_turn = safety_events.filter(event_type=DriverSafetyEventType.SHARP_TURN).count()
            total_events = safety_events.count()

            # Calculate safety score (simple formula)
            safety_score = max(
                Decimal('0.00'),
                Decimal('100.00') - (harsh_braking * 5) - (harsh_accel * 5) - (over_speed * 10) - (sharp_turn * 3),
            )

            # Calculate overall score
            overall_score = safety_score  # Simplified

            # Determine rating
            if overall_score >= 90:
                rating = DriverScoreCard.Rating.EXCELLENT
            elif overall_score >= 75:
                rating = DriverScoreCard.Rating.GOOD
            elif overall_score >= 60:
                rating = DriverScoreCard.Rating.AVERAGE
            elif overall_score >= 40:
                rating = DriverScoreCard.Rating.BELOW_AVERAGE
            else:
                rating = DriverScoreCard.Rating.POOR

            scorecard, created = DriverScoreCard.objects.update_or_create(
                tenant=request.tenant,
                driver=driver,
                period=period,
                period_start=period_start,
                defaults={
                    'period_end': period_end,
                    'total_safety_events': total_events,
                    'harsh_braking_count': harsh_braking,
                    'harsh_acceleration_count': harsh_accel,
                    'over_speeding_count': over_speed,
                    'sharp_turn_count': sharp_turn,
                    'safety_score': safety_score.quantize(Decimal('0.01')),
                    'overall_score': overall_score.quantize(Decimal('0.01')),
                    'rating': rating,
                    'calculated_by': request.user,
                },
            )
            created.append(
                {'driver': driver.name, 'scorecard_id': str(scorecard.id), 'rating': rating, 'created': created}
            )

        return Response({'scorecards': created, 'count': len(created)}, status=201)


class DriverBonusView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        bonuses = (
            DriverBonus.objects.filter(tenant=request.tenant)
            .select_related('driver', 'scorecard', 'approved_by')
            .order_by('-created_at')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            bonuses = bonuses.filter(driver_id=driver_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            bonuses = bonuses.filter(status=status_filter)

        return Response(DriverBonusSerializer(bonuses, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = DriverBonusSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class DriverBonusActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, bonus_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        bonus = get_object_or_404(DriverBonus.objects.select_for_update(), tenant=request.tenant, id=bonus_id)

        if action == 'approve':
            if bonus.status != DriverBonus.Status.PENDING:
                return Response({'error': 'Only pending bonuses can be approved'}, status=409)
            bonus.status = DriverBonus.Status.APPROVED
            bonus.approved_by = request.user
            bonus.approved_at = timezone.now()
            bonus.save(update_fields=['status', 'approved_by', 'approved_at'])

        elif action == 'pay':
            if bonus.status != DriverBonus.Status.APPROVED:
                return Response({'error': 'Only approved bonuses can be paid'}, status=409)
            bonus.status = DriverBonus.Status.PAID
            bonus.paid_at = timezone.now()
            bonus.payment_reference = request.data.get('payment_reference', '')
            bonus.save(update_fields=['status', 'paid_at', 'payment_reference'])

        elif action == 'reject':
            if bonus.status != DriverBonus.Status.PENDING:
                return Response({'error': 'Only pending bonuses can be rejected'}, status=409)
            bonus.status = DriverBonus.Status.REJECTED
            bonus.save(update_fields=['status'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        audit(request, f'FLEET_DRIVER_BONUS_{action.upper()}', bonus)
        return Response(DriverBonusSerializer(bonus).data)


# =============================================================================
# VIOLATIONS & ATTENDANCE
# =============================================================================


class DriverViolationView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        violations = (
            FleetDriverViolation.objects.filter(tenant=request.tenant)
            .select_related('driver', 'branch', 'vehicle', 'trip', 'reported_by', 'resolved_by')
            .order_by('-occurred_at')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            violations = violations.filter(driver_id=driver_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            violations = violations.filter(status=status_filter)

        return Response(FleetDriverViolationSerializer(violations, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetDriverViolationSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, reported_by=request.user)
        return Response(serializer.data, status=201)


class DriverViolationActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, violation_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        violation = get_object_or_404(
            FleetDriverViolation.objects.select_for_update(), tenant=request.tenant, id=violation_id
        )

        status_map = {
            'investigate': FleetDriverViolation.Status.UNDER_INVESTIGATION,
            'confirm': FleetDriverViolation.Status.CONFIRMED,
            'dispute': FleetDriverViolation.Status.DISPUTED,
            'close': FleetDriverViolation.Status.CLOSED,
        }

        if action not in status_map:
            return Response({'error': 'Unknown action'}, status=404)

        violation.status = status_map[action]
        if action in ['confirm', 'close']:
            violation.resolved_at = timezone.now()
            violation.resolved_by = request.user
            violation.resolution_notes = request.data.get('notes', '')
        if action == 'dispute':
            violation.resolution_notes = request.data.get('notes', '')

        violation.save(update_fields=['status', 'resolved_at', 'resolved_by', 'resolution_notes', 'updated_at'])

        audit(request, f'FLEET_DRIVER_VIOLATION_{action.upper()}', violation)
        return Response(FleetDriverViolationSerializer(violation).data)


class DriverAttendanceView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        attendance = (
            FleetDriverAttendance.objects.filter(tenant=request.tenant)
            .select_related('driver', 'branch', 'leave', 'recorded_by')
            .order_by('-date')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            attendance = attendance.filter(driver_id=driver_id)

        date_from = request.query_params.get('date_from')
        if date_from:
            attendance = attendance.filter(date__gte=date_from)

        date_to = request.query_params.get('date_to')
        if date_to:
            attendance = attendance.filter(date__lte=date_to)

        return Response(FleetDriverAttendanceSerializer(attendance, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetDriverAttendanceSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, recorded_by=request.user)
        return Response(serializer.data, status=201)


# =============================================================================
# DISPATCH CHECKLISTS
# =============================================================================


class DispatchChecklistView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        checklists = (
            FleetDispatchChecklist.objects.filter(tenant=request.tenant)
            .select_related('dispatch_plan', 'trip', 'template', 'verified_by')
            .order_by('-created_at')
        )

        trip_id = request.query_params.get('trip_id')
        if trip_id:
            checklists = checklists.filter(trip_id=trip_id)

        return Response(FleetDispatchChecklistSerializer(checklists, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetDispatchChecklistSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class DispatchChecklistActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, checklist_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        checklist = get_object_or_404(
            FleetDispatchChecklist.objects.select_for_update(), tenant=request.tenant, id=checklist_id
        )

        if action == 'verify':
            if checklist.status not in [
                FleetDispatchChecklist.Status.PENDING,
                FleetDispatchChecklist.Status.IN_PROGRESS,
            ]:
                return Response({'error': 'Checklist cannot be verified in current state'}, status=409)
            checklist.status = FleetDispatchChecklist.Status.COMPLETED
            checklist.verified_by = request.user
            checklist.verified_at = timezone.now()
            checklist.save(update_fields=['status', 'verified_by', 'verified_at', 'updated_at'])

        elif action == 'start_loading':
            checklist.loading_started_at = timezone.now()
            checklist.status = FleetDispatchChecklist.Status.IN_PROGRESS
            checklist.save(update_fields=['loading_started_at', 'status', 'updated_at'])

        elif action == 'complete_loading':
            checklist.loading_completed_at = timezone.now()
            checklist.loaded_weight_kg = request.data.get('loaded_weight_kg')
            checklist.seal_number = request.data.get('seal_number', '')
            checklist.seal_verified = request.data.get('seal_verified', False)
            checklist.save(
                update_fields=['loading_completed_at', 'loaded_weight_kg', 'seal_number', 'seal_verified', 'updated_at']
            )

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(FleetDispatchChecklistSerializer(checklist).data)


class DispatchChecklistTemplateView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        templates = FleetDispatchChecklistTemplate.objects.filter(tenant=request.tenant, is_active=True).order_by(
            'name'
        )
        return Response(FleetDispatchChecklistTemplateSerializer(templates, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetDispatchChecklistTemplateSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


# =============================================================================
# TRIP RESCHEDULE & DISPATCH EXCEPTIONS
# =============================================================================


class TripRescheduleView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        reschedules = (
            FleetTripReschedule.objects.filter(tenant=request.tenant)
            .select_related('trip', 'branch', 'requested_by', 'approved_by')
            .order_by('-requested_at')
        )

        trip_id = request.query_params.get('trip_id')
        if trip_id:
            reschedules = reschedules.filter(trip_id=trip_id)

        return Response(FleetTripRescheduleSerializer(reschedules, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetTripRescheduleSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, requested_by=request.user)
        return Response(serializer.data, status=201)


class TripRescheduleActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, reschedule_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        reschedule = get_object_or_404(
            FleetTripReschedule.objects.select_for_update(), tenant=request.tenant, id=reschedule_id
        )

        if action == 'approve':
            if reschedule.status != FleetTripReschedule.Status.REQUESTED:
                return Response({'error': 'Only requested reschedules can be approved'}, status=409)

            reschedule.status = FleetTripReschedule.Status.APPROVED
            reschedule.approved_by = request.user
            reschedule.approved_at = timezone.now()
            reschedule.save(update_fields=['status', 'approved_by', 'approved_at'])

            # Update the trip schedule
            trip = reschedule.trip
            trip.starts_at = reschedule.new_start
            trip.ends_at = reschedule.new_end
            trip.save(update_fields=['starts_at', 'ends_at', 'updated_at'])

        elif action == 'reject':
            if reschedule.status != FleetTripReschedule.Status.REQUESTED:
                return Response({'error': 'Only requested reschedules can be rejected'}, status=409)

            reschedule.status = FleetTripReschedule.Status.REJECTED
            reschedule.rejection_reason = request.data.get('reason', '')
            reschedule.save(update_fields=['status', 'rejection_reason'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        audit(request, f'FLEET_TRIP_RESCHEDULE_{action.upper()}', reschedule)
        return Response(FleetTripRescheduleSerializer(reschedule).data)


class DispatchExceptionView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        exceptions = (
            FleetDispatchException.objects.filter(tenant=request.tenant)
            .select_related('trip', 'driver', 'vehicle', 'branch', 'acknowledged_by', 'resolved_by')
            .order_by('-occurred_at')
        )

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            exceptions = exceptions.filter(driver_id=driver_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            exceptions = exceptions.filter(status=status_filter)

        return Response(FleetDispatchExceptionSerializer(exceptions, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetDispatchExceptionSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class DispatchExceptionActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, exception_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        exception = get_object_or_404(
            FleetDispatchException.objects.select_for_update(), tenant=request.tenant, id=exception_id
        )

        if action == 'acknowledge':
            if exception.status != FleetDispatchException.Status.OPEN:
                return Response({'error': 'Only open exceptions can be acknowledged'}, status=409)
            exception.status = FleetDispatchException.Status.ACKNOWLEDGED
            exception.acknowledged_by = request.user
            exception.acknowledged_at = timezone.now()
            exception.save(update_fields=['status', 'acknowledged_by', 'acknowledged_at', 'updated_at'])

        elif action == 'resolve':
            if exception.status not in [
                FleetDispatchException.Status.OPEN,
                FleetDispatchException.Status.ACKNOWLEDGED,
                FleetDispatchException.Status.IN_PROGRESS,
            ]:
                return Response({'error': 'Exception cannot be resolved in current state'}, status=409)
            exception.status = FleetDispatchException.Status.RESOLVED
            exception.resolved_by = request.user
            exception.resolved_at = timezone.now()
            exception.resolution_notes = request.data.get('notes', '')
            exception.save(update_fields=['status', 'resolved_by', 'resolved_at', 'resolution_notes', 'updated_at'])

        elif action == 'escalate':
            exception.status = FleetDispatchException.Status.ESCALATED
            exception.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        audit(request, f'FLEET_DISPATCH_EXCEPTION_{action.upper()}', exception)
        return Response(FleetDispatchExceptionSerializer(exception).data)


class DriverAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate driver analytics"""
        drivers = FleetDriver.objects.filter(tenant=request.tenant)
        total_drivers = drivers.count()
        active_drivers = drivers.filter(status=FleetDriver.Status.ACTIVE).count()
        on_leave_drivers = drivers.filter(status=FleetDriver.Status.ON_LEAVE).count()

        # Licence expiry
        expiring_soon = (
            drivers.filter(licence_expires_on__lte=date.today() + timedelta(days=30))
            .exclude(licence_expires_on__isnull=True)
            .count()
        )
        medical_expiring = (
            drivers.filter(medical_expires_on__lte=date.today() + timedelta(days=30))
            .exclude(medical_expires_on__isnull=True)
            .count()
        )

        # Open violations
        open_violations = (
            FleetDriverViolation.objects.filter(tenant=request.tenant)
            .exclude(status__in=[FleetDriverViolation.Status.CLOSED, FleetDriverViolation.Status.DISPUTED])
            .count()
        )

        # Leaves active
        active_leaves = DriverLeave.objects.filter(tenant=request.tenant, status=DriverLeave.Status.APPROVED).count()

        # Salary records pending
        pending_salaries = DriverSalaryRecord.objects.filter(
            tenant=request.tenant, status=DriverSalaryRecord.Status.SUBMITTED
        ).count()

        return Response(
            {
                'total_drivers': total_drivers,
                'active_drivers': active_drivers,
                'on_leave_drivers': on_leave_drivers,
                'licence_expiring_30_days': expiring_soon,
                'medical_expiring_30_days': medical_expiring,
                'open_violations': open_violations,
                'active_leaves': active_leaves,
                'pending_salary_approvals': pending_salaries,
            }
        )
