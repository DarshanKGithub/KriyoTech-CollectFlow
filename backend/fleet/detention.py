from decimal import Decimal

from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from audit.models import AuditLog

from .models import (
    DetentionClaim,
    DetentionDebitNote,
    DetentionRule,
    DockAppointment,
    FleetCustomer,
)


class DetentionRuleListCreate(APIView):
    """GET/POST /api/v1/fleet/detention/rules — List and create detention rules."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        rules = DetentionRule.objects.filter(tenant=request.tenant).select_related('customer')

        customer_id = request.query_params.get('customer_id')
        vehicle_type = request.query_params.get('vehicle_type')
        is_active = request.query_params.get('is_active')

        if customer_id:
            rules = rules.filter(customer_id=customer_id)
        if vehicle_type:
            rules = rules.filter(vehicle_type=vehicle_type)
        if is_active is not None:
            rules = rules.filter(is_active=is_active.lower() == 'true')

        rules = rules.order_by('-created_at')

        results = []
        for rule in rules:
            results.append(
                {
                    'id': str(rule.id),
                    'customer_id': str(rule.customer_id),
                    'customer_name': rule.customer.name,
                    'vehicle_type': rule.vehicle_type,
                    'charge_type': rule.charge_type,
                    'free_minutes': rule.free_minutes,
                    'rate_per_hour': str(rule.rate_per_hour),
                    'rate_per_day': str(rule.rate_per_day),
                    'slab_rates': rule.slab_rates,
                    'max_daily_cap': str(rule.max_daily_cap) if rule.max_daily_cap else None,
                    'is_active': rule.is_active,
                    'effective_from': str(rule.effective_from),
                    'effective_to': str(rule.effective_to) if rule.effective_to else None,
                }
            )

        return Response({'results': results})

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create detention rules.')

        customer_id = request.data.get('customer_id')
        if not customer_id:
            raise ValidationError({'customer_id': 'Customer is required.'})

        customer = FleetCustomer.objects.filter(id=customer_id, tenant=request.tenant).first()
        if not customer:
            raise ValidationError({'customer_id': 'Customer not found.'})

        rule = DetentionRule.objects.create(
            tenant=request.tenant,
            customer=customer,
            vehicle_type=request.data.get('vehicle_type', ''),
            charge_type=request.data.get('charge_type', 'PER_HOUR'),
            free_minutes=request.data.get('free_minutes', 120),
            rate_per_hour=Decimal(str(request.data.get('rate_per_hour', '0'))),
            rate_per_day=Decimal(str(request.data.get('rate_per_day', '0'))),
            slab_rates=request.data.get('slab_rates', []),
            max_daily_cap=Decimal(str(request.data['max_daily_cap'])) if request.data.get('max_daily_cap') else None,
            is_active=request.data.get('is_active', True),
            effective_from=request.data.get('effective_from', timezone.localdate()),
            effective_to=request.data.get('effective_to') or None,
            created_by=request.user,
        )

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='DETENTION_RULE_CREATED',
            object_type='DetentionRule',
            object_id=str(rule.id),
            metadata={'customer_id': str(customer_id), 'charge_type': rule.charge_type},
        )

        return Response(
            {
                'id': str(rule.id),
                'message': 'Detention rule created successfully',
            },
            status=201,
        )


class DetentionRuleDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/detention/rules/<rule_id> — Manage detention rule."""

    permission_classes = [HasTenantMembership]

    def get(self, request, rule_id):
        rule = get_object_or_404(DetentionRule.objects.filter(tenant=request.tenant), id=rule_id)
        return Response(
            {
                'id': str(rule.id),
                'customer_id': str(rule.customer_id),
                'customer_name': rule.customer.name,
                'vehicle_type': rule.vehicle_type,
                'charge_type': rule.charge_type,
                'free_minutes': rule.free_minutes,
                'rate_per_hour': str(rule.rate_per_hour),
                'rate_per_day': str(rule.rate_per_day),
                'slab_rates': rule.slab_rates,
                'max_daily_cap': str(rule.max_daily_cap) if rule.max_daily_cap else None,
                'is_active': rule.is_active,
                'effective_from': str(rule.effective_from),
                'effective_to': str(rule.effective_to) if rule.effective_to else None,
            }
        )

    def put(self, request, rule_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update detention rules.')

        rule = get_object_or_404(DetentionRule.objects.filter(tenant=request.tenant), id=rule_id)

        rule.vehicle_type = request.data.get('vehicle_type', rule.vehicle_type)
        rule.charge_type = request.data.get('charge_type', rule.charge_type)
        rule.free_minutes = request.data.get('free_minutes', rule.free_minutes)
        rule.rate_per_hour = Decimal(str(request.data.get('rate_per_hour', rule.rate_per_hour)))
        rule.rate_per_day = Decimal(str(request.data.get('rate_per_day', rule.rate_per_day)))
        rule.slab_rates = request.data.get('slab_rates', rule.slab_rates)
        rule.max_daily_cap = (
            Decimal(str(request.data['max_daily_cap'])) if request.data.get('max_daily_cap') else rule.max_daily_cap
        )
        rule.is_active = request.data.get('is_active', rule.is_active)
        rule.effective_from = request.data.get('effective_from', rule.effective_from)
        rule.effective_to = request.data.get('effective_to') or rule.effective_to
        rule.save()

        return Response({'message': 'Detention rule updated successfully'})

    def delete(self, request, rule_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete detention rules.')

        rule = get_object_or_404(DetentionRule.objects.filter(tenant=request.tenant), id=rule_id)
        rule.delete()
        return Response({'message': 'Detention rule deleted successfully'})


class DetentionClaimListCreate(APIView):
    """GET/POST /api/v1/fleet/detention/claims — List and create detention claims."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        claims = DetentionClaim.objects.filter(tenant=request.tenant).select_related(
            'customer', 'dock_appointment', 'trip', 'vehicle', 'rule_used'
        )

        customer_id = request.query_params.get('customer_id')
        status = request.query_params.get('status')
        claim_type = request.query_params.get('claim_type')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if customer_id:
            claims = claims.filter(customer_id=customer_id)
        if status:
            claims = claims.filter(status=status)
        if claim_type:
            claims = claims.filter(claim_type=claim_type)
        if date_from:
            claims = claims.filter(created_at__date__gte=date_from)
        if date_to:
            claims = claims.filter(created_at__date__lte=date_to)

        claims = claims.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = claims.count()
        items = claims[start:end]

        results = []
        for claim in items:
            results.append(
                {
                    'id': str(claim.id),
                    'claim_number': claim.claim_number,
                    'claim_type': claim.claim_type,
                    'customer_id': str(claim.customer_id),
                    'customer_name': claim.customer.name,
                    'dock_appointment_id': str(claim.dock_appointment_id),
                    'trip_id': str(claim.trip_id) if claim.trip_id else None,
                    'trip_number': claim.trip.trip_number if claim.trip_id else None,
                    'vehicle_reg': claim.vehicle.registration_number if claim.vehicle_id else None,
                    'detention_hours': str(claim.detention_hours),
                    'rate_applied': str(claim.rate_applied),
                    'claim_amount': str(claim.claim_amount),
                    'free_minutes_applied': claim.free_minutes_applied,
                    'status': claim.status,
                    'submitted_at': claim.submitted_at.isoformat() if claim.submitted_at else None,
                    'acknowledged_at': claim.acknowledged_at.isoformat() if claim.acknowledged_at else None,
                    'settled_at': claim.settled_at.isoformat() if claim.settled_at else None,
                    'settled_amount': str(claim.settled_amount) if claim.settled_amount else None,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create detention claims.')

        dock_appointment_id = request.data.get('dock_appointment_id')
        if not dock_appointment_id:
            raise ValidationError({'dock_appointment_id': 'Dock appointment is required.'})

        appointment = get_object_or_404(
            DockAppointment.objects.select_related('order__customer', 'order__trip', 'dock'),
            id=dock_appointment_id,
            tenant=request.tenant,
        )

        # Calculate detention
        detention_hours = appointment.calculate_detention_hours()
        if detention_hours <= 0:
            raise ValidationError({'error': 'No detention hours calculated for this appointment.'})

        # Find applicable rule
        rule = (
            DetentionRule.objects.filter(
                tenant=request.tenant,
                customer=appointment.order.customer,
                is_active=True,
            )
            .filter(Q(vehicle_type='') | Q(vehicle_type=appointment.order.required_vehicle_type))
            .first()
        )

        if not rule:
            raise ValidationError({'error': 'No active detention rule found for this customer.'})

        # Calculate claim amount
        if rule.charge_type == DetentionRule.ChargeType.PER_HOUR:
            claim_amount = (detention_hours * rule.rate_per_hour).quantize(Decimal('0.01'))
            rate_applied = rule.rate_per_hour
        elif rule.charge_type == DetentionRule.ChargeType.PER_DAY:
            days = (detention_hours / 24).quantize(Decimal('1'), rounding='ROUND_UP')
            claim_amount = (days * rule.rate_per_day).quantize(Decimal('0.01'))
            rate_applied = rule.rate_per_day
        else:
            # Slab-based
            claim_amount = Decimal('0.00')
            rate_applied = Decimal('0.00')
            for slab in rule.slab_rates:
                from_hours = Decimal(str(slab.get('from_hours', 0)))
                to_hours = Decimal(str(slab.get('to_hours', 0))) if slab.get('to_hours') else detention_hours
                slab_rate = Decimal(str(slab.get('rate_per_hour', 0)))
                applicable_hours = min(detention_hours, to_hours) - from_hours
                if applicable_hours > 0:
                    claim_amount += (applicable_hours * slab_rate).quantize(Decimal('0.01'))
                    rate_applied = slab_rate

        claim = DetentionClaim.objects.create(
            tenant=request.tenant,
            claim_number=f'DET-{timezone.now().strftime("%Y%m%d")}-{DetentionClaim.objects.filter(tenant=request.tenant).count() + 1:04d}',
            claim_type=request.data.get('claim_type', 'DETENTION'),
            customer=appointment.order.customer,
            dock_appointment=appointment,
            trip=appointment.order.trip if appointment.order.trip_id else None,
            vehicle=appointment.order.trip.vehicle
            if appointment.order.trip_id and appointment.order.trip.vehicle_id
            else None,
            detention_hours=detention_hours,
            rate_applied=rate_applied,
            claim_amount=claim_amount,
            free_minutes_applied=appointment.free_minutes_snapshot or 0,
            rule_used=rule,
            status=DetentionClaim.Status.DRAFT,
            evidence_photos=request.data.get('evidence_photos', []),
            evidence_notes=request.data.get('evidence_notes', ''),
            created_by=request.user,
        )

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='DETENTION_CLAIM_CREATED',
            object_type='DetentionClaim',
            object_id=str(claim.id),
            metadata={
                'claim_number': claim.claim_number,
                'customer_id': str(claim.customer_id),
                'detention_hours': str(detention_hours),
                'claim_amount': str(claim_amount),
            },
        )

        return Response(
            {
                'id': str(claim.id),
                'claim_number': claim.claim_number,
                'detention_hours': str(detention_hours),
                'claim_amount': str(claim_amount),
                'message': 'Detention claim created successfully',
            },
            status=201,
        )


class DetentionClaimDetail(APIView):
    """GET/PUT /api/v1/fleet/detention/claims/<claim_id> — Manage detention claim."""

    permission_classes = [HasTenantMembership]

    def get(self, request, claim_id):
        claim = get_object_or_404(
            DetentionClaim.objects.select_related(
                'customer', 'dock_appointment', 'trip', 'vehicle', 'rule_used', 'submitted_by'
            ).filter(tenant=request.tenant),
            id=claim_id,
        )
        return Response(
            {
                'id': str(claim.id),
                'claim_number': claim.claim_number,
                'claim_type': claim.claim_type,
                'customer_id': str(claim.customer_id),
                'customer_name': claim.customer.name,
                'dock_appointment_id': str(claim.dock_appointment_id),
                'trip_id': str(claim.trip_id) if claim.trip_id else None,
                'trip_number': claim.trip.trip_number if claim.trip_id else None,
                'vehicle_reg': claim.vehicle.registration_number if claim.vehicle_id else None,
                'detention_hours': str(claim.detention_hours),
                'rate_applied': str(claim.rate_applied),
                'claim_amount': str(claim.claim_amount),
                'free_minutes_applied': claim.free_minutes_applied,
                'evidence_photos': claim.evidence_photos,
                'evidence_notes': claim.evidence_notes,
                'status': claim.status,
                'submitted_at': claim.submitted_at.isoformat() if claim.submitted_at else None,
                'acknowledged_at': claim.acknowledged_at.isoformat() if claim.acknowledged_at else None,
                'settled_at': claim.settled_at.isoformat() if claim.settled_at else None,
                'settled_amount': str(claim.settled_amount) if claim.settled_amount else None,
                'dispute_notes': claim.dispute_notes,
            }
        )

    def put(self, request, claim_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update detention claims.')

        claim = get_object_or_404(DetentionClaim.objects.filter(tenant=request.tenant), id=claim_id)

        action = request.data.get('action')
        if action == 'submit':
            if claim.status != DetentionClaim.Status.DRAFT:
                raise ValidationError({'error': 'Only draft claims can be submitted.'})
            claim.status = DetentionClaim.Status.SUBMITTED
            claim.submitted_at = timezone.now()
            claim.submitted_by = request.user
            claim.save(update_fields=['status', 'submitted_at', 'submitted_by', 'updated_at'])

            AuditLog.objects.create(
                tenant=request.tenant,
                actor=request.user,
                action='DETENTION_CLAIM_SUBMITTED',
                object_type='DetentionClaim',
                object_id=str(claim.id),
                metadata={'claim_number': claim.claim_number},
            )

        elif action == 'acknowledge':
            if claim.status not in [DetentionClaim.Status.SUBMITTED, DetentionClaim.Status.DISPUTED]:
                raise ValidationError({'error': 'Claim must be submitted to acknowledge.'})
            claim.status = DetentionClaim.Status.ACKNOWLEDGED
            claim.acknowledged_at = timezone.now()
            claim.acknowledged_by = request.user
            claim.save(update_fields=['status', 'acknowledged_at', 'acknowledged_by', 'updated_at'])

        elif action == 'settle':
            if claim.status not in [
                DetentionClaim.Status.SUBMITTED,
                DetentionClaim.Status.ACKNOWLEDGED,
                DetentionClaim.Status.DISPUTED,
            ]:
                raise ValidationError({'error': 'Claim must be acknowledged or disputed to settle.'})
            settled_amount = Decimal(str(request.data.get('settled_amount', claim.claim_amount)))
            settlement_ref = request.data.get('settlement_reference', '')
            claim.status = DetentionClaim.Status.SETTLED
            claim.settled_at = timezone.now()
            claim.settled_amount = settled_amount
            claim.settlement_reference = settlement_ref
            claim.save(update_fields=['status', 'settled_at', 'settled_amount', 'settlement_reference', 'updated_at'])

            # Create debit note
            debit_note = self._create_debit_note(claim, settled_amount, request.user)

        elif action == 'reject':
            if claim.status not in [DetentionClaim.Status.SUBMITTED, DetentionClaim.Status.ACKNOWLEDGED]:
                raise ValidationError({'error': 'Claim must be submitted to reject.'})
            claim.status = DetentionClaim.Status.REJECTED
            claim.rejected_at = timezone.now()
            claim.rejected_by = request.user
            claim.rejection_reason = request.data.get('rejection_reason', '')
            claim.save(update_fields=['status', 'rejected_at', 'rejected_by', 'rejection_reason', 'updated_at'])

        elif action == 'dispute':
            claim.status = DetentionClaim.Status.DISPUTED
            claim.dispute_notes = request.data.get('dispute_notes', '')
            claim.save(update_fields=['status', 'dispute_notes', 'updated_at'])

        return Response({'message': f'Claim {action} successful', 'status': claim.status})

    def _create_debit_note(self, claim, amount, user):
        from .models import DetentionDebitNote

        debit_note = DetentionDebitNote.objects.create(
            tenant=claim.tenant,
            debit_note_number=f'DN-DET-{timezone.now().strftime("%Y%m%d")}-{DetentionDebitNote.objects.filter(tenant=claim.tenant).count() + 1:04d}',
            customer=claim.customer,
            claim=claim,
            amount=amount,
            taxable_amount=amount,
            gst_rate=Decimal('18.00'),
            cgst_amount=(amount * Decimal('0.09')).quantize(Decimal('0.01')),
            sgst_amount=(amount * Decimal('0.09')).quantize(Decimal('0.01')),
            igst_amount=Decimal('0.00'),
            status=DetentionDebitNote.Status.ISSUED,
            issued_at=timezone.now(),
            issued_by=user,
        )
        return debit_note


class DetentionDebitNoteList(APIView):
    """GET /api/v1/fleet/detention/debit-notes — List detention debit notes."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        debit_notes = (
            DetentionDebitNote.objects.filter(tenant=request.tenant)
            .select_related('customer', 'claim', 'issued_by')
            .order_by('-issued_at')
        )

        customer_id = request.query_params.get('customer_id')
        status = request.query_params.get('status')

        if customer_id:
            debit_notes = debit_notes.filter(customer_id=customer_id)
        if status:
            debit_notes = debit_notes.filter(status=status)

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = debit_notes.count()
        items = debit_notes[start:end]

        results = []
        for dn in items:
            results.append(
                {
                    'id': str(dn.id),
                    'debit_note_number': dn.debit_note_number,
                    'customer_id': str(dn.customer_id),
                    'customer_name': dn.customer.name,
                    'claim_id': str(dn.claim_id),
                    'claim_number': dn.claim.claim_number if dn.claim_id else None,
                    'amount': str(dn.amount),
                    'taxable_amount': str(dn.taxable_amount),
                    'gst_rate': str(dn.gst_rate),
                    'cgst_amount': str(dn.cgst_amount),
                    'sgst_amount': str(dn.sgst_amount),
                    'igst_amount': str(dn.igst_amount),
                    'total_with_tax': str(dn.amount + dn.cgst_amount + dn.sgst_amount + dn.igst_amount),
                    'status': dn.status,
                    'issued_at': dn.issued_at.isoformat() if dn.issued_at else None,
                    'issued_by': dn.issued_by.email if dn.issued_by else None,
                    'paid_at': dn.paid_at.isoformat() if dn.paid_at else None,
                    'payment_reference': dn.payment_reference,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )


class DockAppointmentDetention(APIView):
    """GET /api/v1/fleet/dock-appointments/<appointment_id>/detention — Get detention calculation for appointment."""

    permission_classes = [HasTenantMembership]

    def get(self, request, appointment_id):
        appointment = get_object_or_404(
            DockAppointment.objects.select_related('dock', 'order__customer').filter(tenant=request.tenant),
            id=appointment_id,
        )

        detention_hours = appointment.calculate_detention_hours()
        detention_amount = appointment.calculate_detention_amount()

        # Find applicable rule
        rule = (
            DetentionRule.objects.filter(
                tenant=request.tenant,
                customer=appointment.order.customer,
                is_active=True,
            )
            .filter(Q(vehicle_type='') | Q(vehicle_type=appointment.order.required_vehicle_type))
            .first()
        )

        return Response(
            {
                'appointment_id': str(appointment.id),
                'dock_name': appointment.dock.name,
                'order_number': appointment.order.order_number,
                'customer_name': appointment.order.customer.name,
                'appointment_type': appointment.appointment_type,
                'starts_at': appointment.starts_at.isoformat(),
                'ends_at': appointment.ends_at.isoformat(),
                'checked_in_at': appointment.checked_in_at.isoformat() if appointment.checked_in_at else None,
                'loading_started_at': appointment.loading_started_at.isoformat()
                if appointment.loading_started_at
                else None,
                'loading_finished_at': appointment.loading_finished_at.isoformat()
                if appointment.loading_finished_at
                else None,
                'free_minutes': appointment.free_minutes_snapshot,
                'rate_per_hour': str(appointment.rate_snapshot) if appointment.rate_snapshot else None,
                'detention_hours': str(detention_hours),
                'detention_amount': str(detention_amount),
                'applicable_rule': {
                    'id': str(rule.id),
                    'charge_type': rule.charge_type,
                    'free_minutes': rule.free_minutes,
                    'rate_per_hour': str(rule.rate_per_hour),
                }
                if rule
                else None,
                'has_claim': hasattr(appointment, 'detention_claims') and appointment.detention_claims.exists(),
            }
        )


# Add import for get_object_or_404
from django.shortcuts import get_object_or_404
