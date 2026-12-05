from decimal import Decimal

from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership

from .models import (
    ClaimDocument,
    ClaimSettlement,
    FleetDriver,
    FleetVehicle,
    InsuranceBroker,
    InsuranceClaim,
    InsurancePolicy,
    InsurancePremiumPayment,
    InsuranceRenewal,
)

# =============================================================================
# INSURANCE POLICY APIs
# =============================================================================


class InsurancePolicyListCreate(APIView):
    """GET/POST /api/v1/fleet/insurance/policies — List and create insurance policies."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        policies = InsurancePolicy.objects.filter(tenant=request.tenant).select_related('vehicle', 'driver')

        status = request.query_params.get('status')
        policy_type = request.query_params.get('policy_type')
        vehicle_id = request.query_params.get('vehicle_id')
        driver_id = request.query_params.get('driver_id')
        renewal_due = request.query_params.get('renewal_due')

        if status:
            policies = policies.filter(status=status)
        if policy_type:
            policies = policies.filter(policy_type=policy_type)
        if vehicle_id:
            policies = policies.filter(vehicle_id=vehicle_id)
        if driver_id:
            policies = policies.filter(driver_id=driver_id)
        if renewal_due is not None:
            days = int(renewal_due)
            cutoff = timezone.localdate() + timezone.timedelta(days=days)
            policies = policies.filter(end_date__lte=cutoff, status=InsurancePolicy.Status.ACTIVE)

        policies = policies.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = policies.count()
        items = policies[start:end]

        results = []
        for p in items:
            results.append(
                {
                    'id': str(p.id),
                    'policy_number': p.policy_number,
                    'policy_type': p.policy_type,
                    'insurer_name': p.insurer_name,
                    'vehicle_id': str(p.vehicle_id) if p.vehicle_id else None,
                    'vehicle_reg': p.vehicle.registration_number if p.vehicle_id else None,
                    'driver_id': str(p.driver_id) if p.driver_id else None,
                    'driver_name': p.driver.name if p.driver_id else None,
                    'sum_insured': str(p.sum_insured),
                    'premium_amount': str(p.premium_amount),
                    'total_premium': str(p.total_premium),
                    'start_date': str(p.start_date),
                    'end_date': str(p.end_date),
                    'payment_frequency': p.payment_frequency,
                    'status': p.status,
                    'paid_premium': str(p.paid_premium),
                    'outstanding_premium': str(p.outstanding_premium),
                    'is_renewal_due': p.is_renewal_due(30),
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
            raise PermissionDenied('Only fleet managers or finance can create insurance policies.')

        vehicle_id = request.data.get('vehicle_id')
        if vehicle_id:
            vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)
        else:
            vehicle = None

        driver_id = request.data.get('driver_id')
        if driver_id:
            driver = get_object_or_404(FleetDriver.objects.filter(tenant=request.tenant), id=driver_id)
        else:
            driver = None

        policy = InsurancePolicy.objects.create(
            tenant=request.tenant,
            policy_number=request.data.get('policy_number', '').strip(),
            policy_type=request.data.get('policy_type', 'VEHICLE_COMPREHENSIVE'),
            insurer_name=request.data.get('insurer_name', '').strip(),
            insurer_branch=request.data.get('insurer_branch', '').strip(),
            insurer_contact_person=request.data.get('insurer_contact_person', '').strip(),
            insurer_phone=request.data.get('insurer_phone', '').strip(),
            insurer_email=request.data.get('insurer_email', '').strip(),
            sum_insured=Decimal(str(request.data.get('sum_insured', '0'))),
            premium_amount=Decimal(str(request.data.get('premium_amount', '0'))),
            gst_amount=Decimal(str(request.data.get('gst_amount', '0'))),
            total_premium=Decimal(str(request.data.get('total_premium', '0'))),
            start_date=request.data.get('start_date'),
            end_date=request.data.get('end_date'),
            payment_frequency=request.data.get('payment_frequency', 'ANNUAL'),
            vehicle=vehicle,
            driver=driver,
            deductible_amount=Decimal(str(request.data.get('deductible_amount', '0'))),
            coverage_details=request.data.get('coverage_details', {}),
            addon_covers=request.data.get('addon_covers', []),
            auto_renew=request.data.get('auto_renew', False),
            renewal_notice_days=int(request.data.get('renewal_notice_days', 30)),
            notes=request.data.get('notes', '').strip(),
            created_by=request.user,
        )

        # Create premium payment schedule
        self._create_premium_schedule(policy, request.user)

        return Response(
            {
                'id': str(policy.id),
                'policy_number': policy.policy_number,
                'message': 'Insurance policy created successfully',
            },
            status=201,
        )

    def _create_premium_schedule(self, policy, user):
        if policy.payment_frequency == InsurancePolicy.PaymentFrequency.ANNUAL:
            InsurancePremiumPayment.objects.create(
                tenant=policy.tenant,
                policy=policy,
                installment_number=1,
                due_date=policy.start_date,
                amount_due=policy.total_premium,
                status=InsurancePremiumPayment.Status.PENDING,
                created_by=user,
            )
        elif policy.payment_frequency == InsurancePolicy.PaymentFrequency.SEMI_ANNUAL:
            half = policy.total_premium / 2
            InsurancePremiumPayment.objects.create(
                tenant=policy.tenant,
                policy=policy,
                installment_number=1,
                due_date=policy.start_date,
                amount_due=half,
                status=InsurancePremiumPayment.Status.PENDING,
                created_by=user,
            )
            InsurancePremiumPayment.objects.create(
                tenant=policy.tenant,
                policy=policy,
                installment_number=2,
                due_date=policy.start_date + timezone.timedelta(days=182),
                amount_due=half,
                status=InsurancePremiumPayment.Status.PENDING,
                created_by=user,
            )
        elif policy.payment_frequency == InsurancePolicy.PaymentFrequency.QUARTERLY:
            quarter = policy.total_premium / 4
            for i in range(4):
                InsurancePremiumPayment.objects.create(
                    tenant=policy.tenant,
                    policy=policy,
                    installment_number=i + 1,
                    due_date=policy.start_date + timezone.timedelta(days=91 * i),
                    amount_due=quarter,
                    status=InsurancePremiumPayment.Status.PENDING,
                    created_by=user,
                )
        elif policy.payment_frequency == InsurancePolicy.PaymentFrequency.MONTHLY:
            monthly = policy.total_premium / 12
            for i in range(12):
                InsurancePremiumPayment.objects.create(
                    tenant=policy.tenant,
                    policy=policy,
                    installment_number=i + 1,
                    due_date=policy.start_date + timezone.timedelta(days=30 * i),
                    amount_due=monthly,
                    status=InsurancePremiumPayment.Status.PENDING,
                    created_by=user,
                )


class InsurancePolicyDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/insurance/policies/<policy_id> — Manage insurance policy."""

    permission_classes = [HasTenantMembership]

    def get(self, request, policy_id):
        policy = get_object_or_404(
            InsurancePolicy.objects.select_related('vehicle', 'driver').filter(tenant=request.tenant),
            id=policy_id,
        )
        return Response(
            {
                'id': str(policy.id),
                'policy_number': policy.policy_number,
                'policy_type': policy.policy_type,
                'insurer_name': policy.insurer_name,
                'insurer_branch': policy.insurer_branch,
                'insurer_contact_person': policy.insurer_contact_person,
                'insurer_phone': policy.insurer_phone,
                'insurer_email': policy.insurer_email,
                'sum_insured': str(policy.sum_insured),
                'premium_amount': str(policy.premium_amount),
                'gst_amount': str(policy.gst_amount),
                'total_premium': str(policy.total_premium),
                'start_date': str(policy.start_date),
                'end_date': str(policy.end_date),
                'payment_frequency': policy.payment_frequency,
                'vehicle_id': str(policy.vehicle_id) if policy.vehicle_id else None,
                'vehicle_reg': policy.vehicle.registration_number if policy.vehicle_id else None,
                'driver_id': str(policy.driver_id) if policy.driver_id else None,
                'driver_name': policy.driver.name if policy.driver_id else None,
                'deductible_amount': str(policy.deductible_amount),
                'coverage_details': policy.coverage_details,
                'addon_covers': policy.addon_covers,
                'auto_renew': policy.auto_renew,
                'renewal_notice_days': policy.renewal_notice_days,
                'last_renewal_date': str(policy.last_renewal_date) if policy.last_renewal_date else None,
                'next_renewal_date': str(policy.next_renewal_date) if policy.next_renewal_date else None,
                'status': policy.status,
                'paid_premium': str(policy.paid_premium),
                'outstanding_premium': str(policy.outstanding_premium),
                'last_premium_paid_at': policy.last_premium_paid_at.isoformat()
                if policy.last_premium_paid_at
                else None,
            }
        )

    def put(self, request, policy_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update insurance policies.')

        policy = get_object_or_404(InsurancePolicy.objects.filter(tenant=request.tenant), id=policy_id)

        action = request.data.get('action')
        if action == 'cancel':
            if policy.status == InsurancePolicy.Status.CANCELLED:
                raise ValidationError({'error': 'Policy already cancelled.'})
            policy.status = InsurancePolicy.Status.CANCELLED
            policy.cancelled_at = timezone.now()
            policy.cancelled_by = request.user
            policy.cancellation_reason = request.data.get('cancellation_reason', '').strip()
            policy.save(update_fields=['status', 'cancelled_at', 'cancelled_by', 'cancellation_reason', 'updated_at'])

        elif action == 'renew':
            if policy.status != InsurancePolicy.Status.ACTIVE:
                raise ValidationError({'error': 'Only active policies can be renewed.'})
            # Create renewal record
            InsuranceRenewal.objects.create(
                tenant=policy.tenant,
                policy=policy,
                renewal_number=f'REN-{timezone.now().strftime("%Y%m%d")}-{InsuranceRenewal.objects.filter(tenant=policy.tenant).count() + 1:04d}',
                renewal_due_date=policy.end_date + timezone.timedelta(days=1),
                status=InsuranceRenewal.Status.PENDING,
                created_by=request.user,
            )
            policy.last_renewal_date = policy.end_date
            policy.save(update_fields=['last_renewal_date', 'updated_at'])

        else:
            # Regular update
            policy.insurer_name = request.data.get('insurer_name', policy.insurer_name).strip()
            policy.insurer_branch = request.data.get('insurer_branch', policy.insurer_branch).strip()
            policy.insurer_contact_person = request.data.get(
                'insurer_contact_person', policy.insurer_contact_person
            ).strip()
            policy.insurer_phone = request.data.get('insurer_phone', policy.insurer_phone).strip()
            policy.insurer_email = request.data.get('insurer_email', policy.insurer_email).strip()
            policy.sum_insured = Decimal(str(request.data.get('sum_insured', policy.sum_insured)))
            policy.premium_amount = Decimal(str(request.data.get('premium_amount', policy.premium_amount)))
            policy.gst_amount = Decimal(str(request.data.get('gst_amount', policy.gst_amount)))
            policy.total_premium = Decimal(str(request.data.get('total_premium', policy.total_premium)))
            policy.start_date = request.data.get('start_date', policy.start_date)
            policy.end_date = request.data.get('end_date', policy.end_date)
            policy.payment_frequency = request.data.get('payment_frequency', policy.payment_frequency)
            policy.deductible_amount = Decimal(str(request.data.get('deductible_amount', policy.deductible_amount)))
            policy.coverage_details = request.data.get('coverage_details', policy.coverage_details)
            policy.addon_covers = request.data.get('addon_covers', policy.addon_covers)
            policy.auto_renew = request.data.get('auto_renew', policy.auto_renew)
            policy.renewal_notice_days = int(request.data.get('renewal_notice_days', policy.renewal_notice_days))
            policy.status = request.data.get('status', policy.status)
            policy.notes = request.data.get('notes', policy.notes)
            policy.save()

        return Response({'message': 'Insurance policy updated successfully'})

    def delete(self, request, policy_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete insurance policies.')

        policy = get_object_or_404(InsurancePolicy.objects.filter(tenant=request.tenant), id=policy_id)
        if policy.claims.exists():
            raise ValidationError({'error': 'Cannot delete policy with claims. Cancel instead.'})
        policy.delete()
        return Response({'message': 'Insurance policy deleted successfully'})


# =============================================================================
# INSURANCE CLAIM APIs
# =============================================================================


class InsuranceClaimListCreate(APIView):
    """GET/POST /api/v1/fleet/insurance/claims — List and create insurance claims."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        claims = InsuranceClaim.objects.filter(tenant=request.tenant).select_related(
            'policy', 'vehicle', 'driver', 'trip'
        )

        policy_id = request.query_params.get('policy_id')
        vehicle_id = request.query_params.get('vehicle_id')
        driver_id = request.query_params.get('driver_id')
        claim_type = request.query_params.get('claim_type')
        status = request.query_params.get('status')
        priority = request.query_params.get('priority')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if policy_id:
            claims = claims.filter(policy_id=policy_id)
        if vehicle_id:
            claims = claims.filter(vehicle_id=vehicle_id)
        if driver_id:
            claims = claims.filter(driver_id=driver_id)
        if claim_type:
            claims = claims.filter(claim_type=claim_type)
        if status:
            claims = claims.filter(status=status)
        if priority:
            claims = claims.filter(priority=priority)
        if date_from:
            claims = claims.filter(incident_date__date__gte=date_from)
        if date_to:
            claims = claims.filter(incident_date__date__lte=date_to)

        claims = claims.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = claims.count()
        items = claims[start:end]

        results = []
        for c in items:
            results.append(
                {
                    'id': str(c.id),
                    'claim_number': c.claim_number,
                    'insurer_claim_number': c.insurer_claim_number,
                    'policy_id': str(c.policy_id),
                    'policy_number': c.policy.policy_number,
                    'vehicle_id': str(c.vehicle_id),
                    'vehicle_reg': c.vehicle.registration_number,
                    'driver_id': str(c.driver_id) if c.driver_id else None,
                    'driver_name': c.driver.name if c.driver_id else None,
                    'claim_type': c.claim_type,
                    'incident_date': c.incident_date.isoformat(),
                    'incident_location': c.incident_location,
                    'estimated_loss': str(c.estimated_loss),
                    'claim_amount': str(c.claim_amount),
                    'approved_amount': str(c.approved_amount) if c.approved_amount else None,
                    'settled_amount': str(c.settled_amount),
                    'status': c.status,
                    'priority': c.priority,
                    'third_party_involved': c.third_party_involved,
                    'injuries': c.injuries,
                    'fatalities': c.fatalities,
                    'surveyor_name': c.surveyor_name,
                    'survey_completed_at': c.survey_completed_at.isoformat() if c.survey_completed_at else None,
                    'is_disputed': c.is_disputed,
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
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE, Membership.Role.DRIVER}
        if role not in allowed:
            raise PermissionDenied('Only authorized users can create insurance claims.')

        policy_id = request.data.get('policy_id')
        if not policy_id:
            raise ValidationError({'policy_id': 'Policy is required.'})

        policy = get_object_or_404(InsurancePolicy.objects.filter(tenant=request.tenant), id=policy_id)

        vehicle_id = request.data.get('vehicle_id')
        if not vehicle_id:
            raise ValidationError({'vehicle_id': 'Vehicle is required.'})
        vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)

        claim = InsuranceClaim.objects.create(
            tenant=request.tenant,
            claim_number=f'CLM-{timezone.now().strftime("%Y%m%d")}-{InsuranceClaim.objects.filter(tenant=request.tenant).count() + 1:04d}',
            policy=policy,
            claim_type=request.data.get('claim_type', 'ACCIDENT'),
            incident_date=request.data.get('incident_date'),
            incident_location=request.data.get('incident_location', '').strip(),
            incident_latitude=Decimal(str(request.data['incident_latitude']))
            if request.data.get('incident_latitude')
            else None,
            incident_longitude=Decimal(str(request.data['incident_longitude']))
            if request.data.get('incident_longitude')
            else None,
            vehicle=vehicle,
            driver_id=request.data.get('driver_id') or None,
            trip_id=request.data.get('trip_id') or None,
            description=request.data.get('description', '').strip(),
            cause_of_loss=request.data.get('cause_of_loss', '').strip(),
            estimated_loss=Decimal(str(request.data.get('estimated_loss', '0'))),
            third_party_involved=request.data.get('third_party_involved', False),
            third_party_name=request.data.get('third_party_name', '').strip(),
            third_party_contact=request.data.get('third_party_contact', '').strip(),
            third_party_vehicle=request.data.get('third_party_vehicle', '').strip(),
            third_party_insurer=request.data.get('third_party_insurer', '').strip(),
            fir_number=request.data.get('fir_number', '').strip(),
            fir_date=request.data.get('fir_date') or None,
            police_station=request.data.get('police_station', '').strip(),
            injuries=request.data.get('injuries', False),
            injury_details=request.data.get('injury_details', '').strip(),
            fatalities=int(request.data.get('fatalities', 0)),
            hospitalized=int(request.data.get('hospitalized', 0)),
            priority=request.data.get('priority', 'MEDIUM'),
            created_by=request.user,
        )

        # Update policy
        policy.save(update_fields=['updated_at'])

        return Response(
            {
                'id': str(claim.id),
                'claim_number': claim.claim_number,
                'message': 'Insurance claim created successfully',
            },
            status=201,
        )


class InsuranceClaimDetail(APIView):
    """GET/PUT /api/v1/fleet/insurance/claims/<claim_id> — Manage insurance claim."""

    permission_classes = [HasTenantMembership]

    def get(self, request, claim_id):
        claim = get_object_or_404(
            InsuranceClaim.objects.select_related('policy', 'vehicle', 'driver', 'trip', 'survey_report').filter(
                tenant=request.tenant
            ),
            id=claim_id,
        )
        return Response(
            {
                'id': str(claim.id),
                'claim_number': claim.claim_number,
                'insurer_claim_number': claim.insurer_claim_number,
                'policy_id': str(claim.policy_id),
                'policy_number': claim.policy.policy_number,
                'vehicle_id': str(claim.vehicle_id),
                'vehicle_reg': claim.vehicle.registration_number,
                'driver_id': str(claim.driver_id) if claim.driver_id else None,
                'driver_name': claim.driver.name if claim.driver_id else None,
                'claim_type': claim.claim_type,
                'incident_date': claim.incident_date.isoformat(),
                'incident_location': claim.incident_location,
                'incident_latitude': str(claim.incident_latitude) if claim.incident_latitude else None,
                'incident_longitude': str(claim.incident_longitude) if claim.incident_longitude else None,
                'description': claim.description,
                'cause_of_loss': claim.cause_of_loss,
                'estimated_loss': str(claim.estimated_loss),
                'assessed_loss': str(claim.assessed_loss) if claim.assessed_loss else None,
                'salvage_value': str(claim.salvage_value),
                'deductible_applied': str(claim.deductible_applied),
                'claim_amount': str(claim.claim_amount),
                'approved_amount': str(claim.approved_amount) if claim.approved_amount else None,
                'settled_amount': str(claim.settled_amount),
                'third_party_involved': claim.third_party_involved,
                'third_party_name': claim.third_party_name,
                'third_party_contact': claim.third_party_contact,
                'third_party_vehicle': claim.third_party_vehicle,
                'third_party_insurer': claim.third_party_insurer,
                'fir_number': claim.fir_number,
                'fir_date': str(claim.fir_date) if claim.fir_date else None,
                'police_station': claim.police_station,
                'injuries': claim.injuries,
                'injury_details': claim.injury_details,
                'fatalities': claim.fatalities,
                'hospitalized': claim.hospitalized,
                'surveyor_name': claim.surveyor_name,
                'surveyor_contact': claim.surveyor_contact,
                'surveyor_appointment_date': claim.surveyor_appointment_date.isoformat()
                if claim.surveyor_appointment_date
                else None,
                'survey_report_id': str(claim.survey_report_id) if claim.survey_report_id else None,
                'survey_remarks': claim.survey_remarks,
                'documents': claim.documents,
                'status': claim.status,
                'priority': claim.priority,
                'intimated_at': claim.intimated_at.isoformat(),
                'registered_at': claim.registered_at.isoformat() if claim.registered_at else None,
                'documents_submitted_at': claim.documents_submitted_at.isoformat()
                if claim.documents_submitted_at
                else None,
                'survey_completed_at': claim.survey_completed_at.isoformat() if claim.survey_completed_at else None,
                'approved_at': claim.approved_at.isoformat() if claim.approved_at else None,
                'settled_at': claim.settled_at.isoformat() if claim.settled_at else None,
                'closed_at': claim.closed_at.isoformat() if claim.closed_at else None,
                'settlement_mode': claim.settlement_mode,
                'garage_name': claim.garage_name,
                'garage_contact': claim.garage_contact,
                'repair_started_at': claim.repair_started_at.isoformat() if claim.repair_started_at else None,
                'repair_completed_at': claim.repair_completed_at.isoformat() if claim.repair_completed_at else None,
                'is_disputed': claim.is_disputed,
                'dispute_reason': claim.dispute_reason,
                'subrogation_potential': claim.subrogation_potential,
                'subrogation_notes': claim.subrogation_notes,
                'tpa_name': claim.tpa_name,
                'tpa_claim_number': claim.tpa_claim_number,
            }
        )

    def put(self, request, claim_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update insurance claims.')

        claim = get_object_or_404(InsuranceClaim.objects.filter(tenant=request.tenant), id=claim_id)

        action = request.data.get('action')
        if action == 'register':
            if claim.status != InsuranceClaim.Status.INTIMATED:
                raise ValidationError({'error': 'Only intimated claims can be registered.'})
            claim.status = InsuranceClaim.Status.REGISTERED
            claim.registered_at = timezone.now()
            claim.insurer_claim_number = request.data.get('insurer_claim_number', '').strip()
            claim.save(update_fields=['status', 'registered_at', 'insurer_claim_number', 'updated_at'])

        elif action == 'submit_documents':
            if claim.status not in [InsuranceClaim.Status.REGISTERED, InsuranceClaim.Status.DOCUMENTS_PENDING]:
                raise ValidationError({'error': 'Claim must be registered to submit documents.'})
            claim.status = InsuranceClaim.Status.DOCUMENTS_PENDING
            claim.documents_submitted_at = timezone.now()
            claim.documents = request.data.get('documents', claim.documents)
            claim.save(update_fields=['status', 'documents_submitted_at', 'documents', 'updated_at'])

        elif action == 'schedule_survey':
            if claim.status != InsuranceClaim.Status.DOCUMENTS_PENDING:
                raise ValidationError({'error': 'Documents must be submitted first.'})
            claim.status = InsuranceClaim.Status.UNDER_SURVEY
            claim.surveyor_name = request.data.get('surveyor_name', '').strip()
            claim.surveyor_contact = request.data.get('surveyor_contact', '').strip()
            claim.surveyor_appointment_date = request.data.get('surveyor_appointment_date')
            claim.save(
                update_fields=['status', 'surveyor_name', 'surveyor_contact', 'surveyor_appointment_date', 'updated_at']
            )

        elif action == 'complete_survey':
            if claim.status != InsuranceClaim.Status.UNDER_SURVEY:
                raise ValidationError({'error': 'Claim must be under survey.'})
            claim.status = InsuranceClaim.Status.SURVEY_COMPLETED
            claim.survey_completed_at = timezone.now()
            claim.survey_report_id = request.data.get('survey_report_id') or None
            claim.survey_remarks = request.data.get('survey_remarks', '').strip()
            claim.assessed_loss = (
                Decimal(str(request.data['assessed_loss']))
                if request.data.get('assessed_loss')
                else claim.assessed_loss
            )
            claim.salvage_value = Decimal(str(request.data.get('salvage_value', '0')))
            claim.deductible_applied = Decimal(str(request.data.get('deductible_applied', '0')))
            claim.claim_amount = (claim.assessed_loss or Decimal('0')) - claim.deductible_applied - claim.salvage_value
            claim.save(
                update_fields=[
                    'status',
                    'survey_completed_at',
                    'survey_report',
                    'survey_remarks',
                    'assessed_loss',
                    'salvage_value',
                    'deductible_applied',
                    'claim_amount',
                    'updated_at',
                ]
            )

        elif action == 'approve':
            if claim.status != InsuranceClaim.Status.SURVEY_COMPLETED:
                raise ValidationError({'error': 'Survey must be completed first.'})
            claim.status = InsuranceClaim.Status.APPROVED
            claim.approved_at = timezone.now()
            claim.approved_amount = (
                Decimal(str(request.data['approved_amount']))
                if request.data.get('approved_amount')
                else claim.claim_amount
            )
            claim.settlement_mode = request.data.get('settlement_mode', 'REIMBURSEMENT')
            claim.garage_name = request.data.get('garage_name', '').strip()
            claim.garage_contact = request.data.get('garage_contact', '').strip()
            claim.save(
                update_fields=[
                    'status',
                    'approved_at',
                    'approved_amount',
                    'settlement_mode',
                    'garage_name',
                    'garage_contact',
                    'updated_at',
                ]
            )

        elif action == 'reject':
            if claim.status not in [InsuranceClaim.Status.SURVEY_COMPLETED, InsuranceClaim.Status.APPROVED]:
                raise ValidationError({'error': 'Claim must be surveyed or approved to reject.'})
            claim.status = InsuranceClaim.Status.REJECTED
            claim.save(update_fields=['status', 'updated_at'])

        elif action == 'settle':
            if claim.status != InsuranceClaim.Status.APPROVED:
                raise ValidationError({'error': 'Claim must be approved to settle.'})
            settled_amount = Decimal(str(request.data['settled_amount']))
            settlement = ClaimSettlement.objects.create(
                tenant=claim.tenant,
                claim=claim,
                settlement_number=f'STL-{timezone.now().strftime("%Y%m%d")}-{ClaimSettlement.objects.filter(tenant=claim.tenant).count() + 1:04d}',
                settlement_type=ClaimSettlement.SettlementType.FINAL,
                amount=settled_amount,
                tds_amount=Decimal(str(request.data.get('tds_amount', '0'))),
                net_amount=settled_amount - Decimal(str(request.data.get('tds_amount', '0'))),
                status=ClaimSettlement.Status.PAID,
                approved_by=request.user,
                approved_at=timezone.now(),
                paid_by=request.user,
                paid_at=timezone.now(),
                payment_reference=request.data.get('payment_reference', ''),
                utr_number=request.data.get('utr_number', ''),
                bank_account=request.data.get('bank_account', '').strip(),
            )

            claim.status = InsuranceClaim.Status.SETTLED
            claim.settled_at = timezone.now()
            claim.settled_amount = settled_amount
            claim.save(update_fields=['status', 'settled_at', 'settled_amount', 'updated_at'])

        elif action == 'close':
            if claim.status != InsuranceClaim.Status.SETTLED:
                raise ValidationError({'error': 'Only settled claims can be closed.'})
            claim.status = InsuranceClaim.Status.CLOSED
            claim.closed_at = timezone.now()
            claim.save(update_fields=['status', 'closed_at', 'updated_at'])

        elif action == 'reopen':
            if claim.status != InsuranceClaim.Status.CLOSED:
                raise ValidationError({'error': 'Only closed claims can be reopened.'})
            claim.status = InsuranceClaim.Status.REOPENED
            claim.save(update_fields=['status', 'updated_at'])

        else:
            # Regular update
            claim.description = request.data.get('description', claim.description).strip()
            claim.cause_of_loss = request.data.get('cause_of_loss', claim.cause_of_loss).strip()
            claim.estimated_loss = Decimal(str(request.data.get('estimated_loss', claim.estimated_loss)))
            claim.priority = request.data.get('priority', claim.priority)
            claim.third_party_involved = request.data.get('third_party_involved', claim.third_party_involved)
            claim.third_party_name = request.data.get('third_party_name', claim.third_party_name).strip()
            claim.third_party_contact = request.data.get('third_party_contact', claim.third_party_contact).strip()
            claim.fir_number = request.data.get('fir_number', claim.fir_number).strip()
            claim.fir_date = request.data.get('fir_date') or claim.fir_date
            claim.police_station = request.data.get('police_station', claim.police_station).strip()
            claim.injuries = request.data.get('injuries', claim.injuries)
            claim.injury_details = request.data.get('injury_details', claim.injury_details).strip()
            claim.fatalities = int(request.data.get('fatalities', claim.fatalities))
            claim.hospitalized = int(request.data.get('hospitalized', claim.hospitalized))
            claim.notes = request.data.get('notes', claim.notes)
            claim.save()

        return Response({'message': f'Claim {action} successful', 'status': claim.status})


# =============================================================================
# CLAIM DOCUMENT APIs
# =============================================================================


class ClaimDocumentListCreate(APIView):
    """GET/POST /api/v1/fleet/insurance/claims/<claim_id>/documents — Manage claim documents."""

    permission_classes = [HasTenantMembership]

    def get(self, request, claim_id):
        claim = get_object_or_404(InsuranceClaim.objects.filter(tenant=request.tenant), id=claim_id)

        documents = ClaimDocument.objects.filter(tenant=request.tenant, claim=claim).select_related(
            'document', 'uploaded_by'
        )

        results = []
        for doc in documents:
            results.append(
                {
                    'id': str(doc.id),
                    'document_type': doc.document_type,
                    'document_id': str(doc.document_id),
                    'document_name': doc.document.name if doc.document else None,
                    'description': doc.description,
                    'is_mandatory': doc.is_mandatory,
                    'uploaded_by': doc.uploaded_by.email if doc.uploaded_by else None,
                    'uploaded_at': doc.uploaded_at.isoformat(),
                }
            )

        return Response({'results': results})

    def post(self, request, claim_id):
        claim = get_object_or_404(InsuranceClaim.objects.filter(tenant=request.tenant), id=claim_id)

        document_id = request.data.get('document_id')
        if not document_id:
            raise ValidationError({'document_id': 'Document is required.'})

        from documents.models import Document

        document = get_object_or_404(Document.objects.filter(tenant=request.tenant), id=document_id)

        doc = ClaimDocument.objects.create(
            tenant=request.tenant,
            claim=claim,
            document_type=request.data.get('document_type', 'OTHER'),
            document=document,
            description=request.data.get('description', '').strip(),
            is_mandatory=request.data.get('is_mandatory', False),
            uploaded_by=request.user,
        )

        # Update claim status if all mandatory docs uploaded
        mandatory_count = ClaimDocument.objects.filter(tenant=request.tenant, claim=claim, is_mandatory=True).count()
        uploaded_mandatory = ClaimDocument.objects.filter(tenant=request.tenant, claim=claim, is_mandatory=True).count()
        if mandatory_count > 0 and uploaded_mandatory >= mandatory_count:
            if claim.status == InsuranceClaim.Status.DOCUMENTS_PENDING:
                claim.status = InsuranceClaim.Status.UNDER_SURVEY
                claim.save(update_fields=['status', 'updated_at'])

        return Response({'id': str(doc.id), 'message': 'Document uploaded successfully'}, status=201)


# =============================================================================
# CLAIM SETTLEMENT APIs
# =============================================================================


class ClaimSettlementListCreate(APIView):
    """GET/POST /api/v1/fleet/insurance/claims/<claim_id>/settlements — Manage claim settlements."""

    permission_classes = [HasTenantMembership]

    def get(self, request, claim_id):
        claim = get_object_or_404(InsuranceClaim.objects.filter(tenant=request.tenant), id=claim_id)

        settlements = ClaimSettlement.objects.filter(tenant=request.tenant, claim=claim).select_related(
            'approved_by', 'paid_by'
        )

        results = []
        for s in settlements:
            results.append(
                {
                    'id': str(s.id),
                    'settlement_number': s.settlement_number,
                    'settlement_type': s.settlement_type,
                    'amount': str(s.amount),
                    'tds_amount': str(s.tds_amount),
                    'net_amount': str(s.net_amount),
                    'status': s.status,
                    'approved_by': s.approved_by.email if s.approved_by else None,
                    'approved_at': s.approved_at.isoformat() if s.approved_at else None,
                    'paid_at': s.paid_at.isoformat() if s.paid_at else None,
                    'paid_by': s.paid_by.email if s.paid_by else None,
                    'payment_reference': s.payment_reference,
                    'utr_number': s.utr_number,
                    'bank_account': s.bank_account,
                }
            )

        return Response({'results': results})

    def post(self, request, claim_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create settlements.')

        claim = get_object_or_404(InsuranceClaim.objects.filter(tenant=request.tenant), id=claim_id)

        if claim.status != InsuranceClaim.Status.APPROVED:
            raise ValidationError({'error': 'Claim must be approved to create settlement.'})

        settlement = ClaimSettlement.objects.create(
            tenant=request.tenant,
            claim=claim,
            settlement_number=f'STL-{timezone.now().strftime("%Y%m%d")}-{ClaimSettlement.objects.filter(tenant=request.tenant).count() + 1:04d}',
            settlement_type=request.data.get('settlement_type', 'FINAL'),
            amount=Decimal(str(request.data.get('amount', '0'))),
            tds_amount=Decimal(str(request.data.get('tds_amount', '0'))),
            net_amount=Decimal(str(request.data.get('net_amount', '0'))),
            status=ClaimSettlement.Status.APPROVED,
            approved_by=request.user,
            approved_at=timezone.now(),
            created_by=request.user,
        )

        return Response(
            {
                'id': str(settlement.id),
                'settlement_number': settlement.settlement_number,
                'message': 'Settlement created successfully',
            },
            status=201,
        )


class ClaimSettlementRelease(APIView):
    """POST /api/v1/fleet/insurance/settlements/<settlement_id>/release — Release settlement payment."""

    permission_classes = [HasTenantMembership]

    def post(self, request, settlement_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can release settlements.')

        settlement = get_object_or_404(ClaimSettlement.objects.filter(tenant=request.tenant), id=settlement_id)

        if settlement.status != ClaimSettlement.Status.APPROVED:
            raise ValidationError({'error': 'Settlement must be approved to release.'})

        settlement.status = ClaimSettlement.Status.PAID
        settlement.paid_at = timezone.now()
        settlement.paid_by = request.user
        settlement.payment_reference = request.data.get('payment_reference', '')
        settlement.utr_number = request.data.get('utr_number', '')
        settlement.bank_account = request.data.get('bank_account', '').strip()
        settlement.save(
            update_fields=[
                'status',
                'paid_at',
                'paid_by',
                'payment_reference',
                'utr_number',
                'bank_account',
                'updated_at',
            ]
        )

        # Update claim settled amount
        claim = settlement.claim
        claim.settled_amount = (claim.settled_amount or Decimal('0')) + settlement.net_amount
        if claim.settled_amount >= (claim.approved_amount or claim.claim_amount):
            claim.status = InsuranceClaim.Status.SETTLED
            claim.settled_at = timezone.now()
        claim.save(update_fields=['settled_amount', 'status', 'settled_at', 'updated_at'])

        return Response({'message': 'Settlement released successfully'})


# =============================================================================
# INSURANCE PREMIUM PAYMENT APIs
# =============================================================================


class InsurancePremiumPaymentListCreate(APIView):
    """GET/POST /api/v1/fleet/insurance/premium-payments — List and create premium payments."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        payments = InsurancePremiumPayment.objects.filter(tenant=request.tenant).select_related('policy', 'paid_by')

        policy_id = request.query_params.get('policy_id')
        status = request.query_params.get('status')
        overdue = request.query_params.get('overdue')

        if policy_id:
            payments = payments.filter(policy_id=policy_id)
        if status:
            payments = payments.filter(status=status)
        if overdue is not None and overdue.lower() == 'true':
            payments = payments.filter(
                due_date__lt=timezone.localdate(),
                status__in=[InsurancePremiumPayment.Status.PENDING, InsurancePremiumPayment.Status.PARTIAL],
            )

        payments = payments.order_by('due_date')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = payments.count()
        items = payments[start:end]

        results = []
        for p in items:
            results.append(
                {
                    'id': str(p.id),
                    'policy_id': str(p.policy_id),
                    'policy_number': p.policy.policy_number,
                    'installment_number': p.installment_number,
                    'due_date': str(p.due_date),
                    'amount_due': str(p.amount_due),
                    'amount_paid': str(p.amount_paid),
                    'status': p.status,
                    'paid_at': p.paid_at.isoformat() if p.paid_at else None,
                    'payment_mode': p.payment_mode,
                    'payment_reference': p.payment_reference,
                    'late_fee': str(p.late_fee),
                    'penalty_interest': str(p.penalty_interest),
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
            raise PermissionDenied('Only fleet managers or finance can create premium payments.')

        policy_id = request.data.get('policy_id')
        if not policy_id:
            raise ValidationError({'policy_id': 'Policy is required.'})

        policy = get_object_or_404(InsurancePolicy.objects.filter(tenant=request.tenant), id=policy_id)

        payment = InsurancePremiumPayment.objects.create(
            tenant=request.tenant,
            policy=policy,
            installment_number=int(request.data.get('installment_number', 1)),
            due_date=request.data.get('due_date'),
            amount_due=Decimal(str(request.data.get('amount_due', '0'))),
            status=InsurancePremiumPayment.Status.PENDING,
            created_by=request.user,
        )

        return Response({'id': str(payment.id), 'message': 'Premium payment created successfully'}, status=201)


class InsurancePremiumPaymentPay(APIView):
    """POST /api/v1/fleet/insurance/premium-payments/<payment_id>/pay — Record premium payment."""

    permission_classes = [HasTenantMembership]

    def post(self, request, payment_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can record premium payments.')

        payment = get_object_or_404(InsurancePremiumPayment.objects.filter(tenant=request.tenant), id=payment_id)

        if payment.status in [InsurancePremiumPayment.Status.PAID, InsurancePremiumPayment.Status.WAIVED]:
            raise ValidationError({'error': 'Payment already processed.'})

        amount_paid = Decimal(str(request.data.get('amount_paid', '0')))
        if amount_paid <= 0:
            raise ValidationError({'amount_paid': 'Amount must be positive.'})

        payment.amount_paid += amount_paid
        payment.paid_at = timezone.now()
        payment.paid_by = request.user
        payment.payment_mode = request.data.get('payment_mode', '')
        payment.payment_reference = request.data.get('payment_reference', '')
        payment.utr_number = request.data.get('utr_number', '')

        if payment.amount_paid >= payment.amount_due:
            payment.status = InsurancePremiumPayment.Status.PAID
        elif payment.amount_paid > 0:
            payment.status = InsurancePremiumPayment.Status.PARTIAL
        else:
            payment.status = InsurancePremiumPayment.Status.PENDING

        payment.late_fee = Decimal(str(request.data.get('late_fee', '0')))
        payment.penalty_interest = Decimal(str(request.data.get('penalty_interest', '0')))

        payment.save(
            update_fields=[
                'amount_paid',
                'paid_at',
                'paid_by',
                'payment_mode',
                'payment_reference',
                'utr_number',
                'status',
                'late_fee',
                'penalty_interest',
                'updated_at',
            ]
        )

        # Update policy paid premium
        policy = payment.policy
        policy.paid_premium = (policy.paid_premium or Decimal('0')) + amount_paid
        policy.outstanding_premium = max(Decimal('0'), (policy.total_premium or Decimal('0')) - policy.paid_premium)
        policy.last_premium_paid_at = timezone.now()
        policy.save(update_fields=['paid_premium', 'outstanding_premium', 'last_premium_paid_at', 'updated_at'])

        return Response({'message': 'Premium payment recorded successfully', 'status': payment.status})


# =============================================================================
# INSURANCE RENEWAL APIs
# =============================================================================


class InsuranceRenewalListCreate(APIView):
    """GET/POST /api/v1/fleet/insurance/renewals — List and create renewals."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        renewals = InsuranceRenewal.objects.filter(tenant=request.tenant).select_related('policy', 'decided_by')

        policy_id = request.query_params.get('policy_id')
        status = request.query_params.get('status')
        due_soon = request.query_params.get('due_soon')

        if policy_id:
            renewals = renewals.filter(policy_id=policy_id)
        if status:
            renewals = renewals.filter(status=status)
        if due_soon is not None and due_soon.lower() == 'true':
            renewals = renewals.filter(renewal_due_date__lte=timezone.localdate() + timezone.timedelta(days=30))

        renewals = renewals.order_by('renewal_due_date')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = renewals.count()
        items = renewals[start:end]

        results = []
        for r in items:
            results.append(
                {
                    'id': str(r.id),
                    'renewal_number': r.renewal_number,
                    'policy_id': str(r.policy_id),
                    'policy_number': r.policy.policy_number,
                    'renewal_due_date': str(r.renewal_due_date),
                    'quoted_premium': str(r.quoted_premium) if r.quoted_premium else None,
                    'quoted_sum_insured': str(r.quoted_sum_insured) if r.quoted_sum_insured else None,
                    'premium_change_percentage': str(r.premium_change_percentage)
                    if r.premium_change_percentage
                    else None,
                    'status': r.status,
                    'decision_date': str(r.decision_date) if r.decision_date else None,
                    'renewed_at': r.renewed_at.isoformat() if r.renewed_at else None,
                    'new_policy_number': r.new_policy_number,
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
            raise PermissionDenied('Only fleet managers or finance can create renewals.')

        policy_id = request.data.get('policy_id')
        if not policy_id:
            raise ValidationError({'policy_id': 'Policy is required.'})

        policy = get_object_or_404(InsurancePolicy.objects.filter(tenant=request.tenant), id=policy_id)

        renewal = InsuranceRenewal.objects.create(
            tenant=request.tenant,
            policy=policy,
            renewal_number=f'REN-{timezone.now().strftime("%Y%m%d")}-{InsuranceRenewal.objects.filter(tenant=request.tenant).count() + 1:04d}',
            renewal_due_date=request.data.get('renewal_due_date', policy.end_date + timezone.timedelta(days=1)),
            quoted_premium=Decimal(str(request.data['quoted_premium'])) if request.data.get('quoted_premium') else None,
            quoted_sum_insured=Decimal(str(request.data['quoted_sum_insured']))
            if request.data.get('quoted_sum_insured')
            else None,
            premium_change_percentage=Decimal(str(request.data['premium_change_percentage']))
            if request.data.get('premium_change_percentage')
            else None,
            status=InsuranceRenewal.Status.PENDING,
            created_by=request.user,
        )

        return Response(
            {
                'id': str(renewal.id),
                'renewal_number': renewal.renewal_number,
                'message': 'Renewal created successfully',
            },
            status=201,
        )


class InsuranceRenewalDetail(APIView):
    """GET/PUT /api/v1/fleet/insurance/renewals/<renewal_id> — Manage renewal."""

    permission_classes = [HasTenantMembership]

    def get(self, request, renewal_id):
        renewal = get_object_or_404(
            InsuranceRenewal.objects.select_related('policy', 'renewed_policy', 'decided_by').filter(
                tenant=request.tenant
            ),
            id=renewal_id,
        )
        return Response(
            {
                'id': str(renewal.id),
                'renewal_number': renewal.renewal_number,
                'policy_id': str(renewal.policy_id),
                'policy_number': renewal.policy.policy_number,
                'renewal_due_date': str(renewal.renewal_due_date),
                'quoted_premium': str(renewal.quoted_premium) if renewal.quoted_premium else None,
                'quoted_sum_insured': str(renewal.quoted_sum_insured) if renewal.quoted_sum_insured else None,
                'premium_change_percentage': str(renewal.premium_change_percentage)
                if renewal.premium_change_percentage
                else None,
                'insurer_quotation_ref': renewal.insurer_quotation_ref,
                'quotation_date': str(renewal.quotation_date) if renewal.quotation_date else None,
                'quotation_valid_till': str(renewal.quotation_valid_till) if renewal.quotation_valid_till else None,
                'negotiated_premium': str(renewal.negotiated_premium) if renewal.negotiated_premium else None,
                'negotiation_notes': renewal.negotiation_notes,
                'status': renewal.status,
                'decision_date': str(renewal.decision_date) if renewal.decision_date else None,
                'decline_reason': renewal.decline_reason,
                'renewed_at': renewal.renewed_at.isoformat() if renewal.renewed_at else None,
                'new_policy_number': renewal.new_policy_number,
            }
        )

    def put(self, request, renewal_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update renewals.')

        renewal = get_object_or_404(InsuranceRenewal.objects.filter(tenant=request.tenant), id=renewal_id)

        action = request.data.get('action')
        if action == 'quote':
            renewal.quoted_premium = (
                Decimal(str(request.data['quoted_premium']))
                if request.data.get('quoted_premium')
                else renewal.quoted_premium
            )
            renewal.quoted_sum_insured = (
                Decimal(str(request.data['quoted_sum_insured']))
                if request.data.get('quoted_sum_insured')
                else renewal.quoted_sum_insured
            )
            renewal.insurer_quotation_ref = request.data.get('insurer_quotation_ref', '').strip()
            renewal.quotation_date = request.data.get('quotation_date') or timezone.localdate()
            renewal.quotation_valid_till = request.data.get('quotation_valid_till') or None
            renewal.status = InsuranceRenewal.Status.QUOTED
            renewal.save(
                update_fields=[
                    'quoted_premium',
                    'quoted_sum_insured',
                    'insurer_quotation_ref',
                    'quotation_date',
                    'quotation_valid_till',
                    'status',
                    'updated_at',
                ]
            )

        elif action == 'negotiate':
            renewal.negotiated_premium = (
                Decimal(str(request.data['negotiated_premium']))
                if request.data.get('negotiated_premium')
                else renewal.negotiated_premium
            )
            renewal.negotiation_notes = request.data.get('negotiation_notes', '').strip()
            renewal.status = InsuranceRenewal.Status.NEGOTIATING
            renewal.save(update_fields=['negotiated_premium', 'negotiation_notes', 'status', 'updated_at'])

        elif action == 'accept':
            if renewal.status not in [InsuranceRenewal.Status.QUOTED, InsuranceRenewal.Status.NEGOTIATING]:
                raise ValidationError({'error': 'Renewal must be quoted or negotiated to accept.'})
            renewal.status = InsuranceRenewal.Status.ACCEPTED
            renewal.decision_date = timezone.localdate()
            renewal.decided_by = request.user
            renewal.save(update_fields=['status', 'decision_date', 'decided_by', 'updated_at'])

        elif action == 'decline':
            renewal.status = InsuranceRenewal.Status.DECLINED
            renewal.decision_date = timezone.localdate()
            renewal.decided_by = request.user
            renewal.decline_reason = request.data.get('decline_reason', '').strip()
            renewal.save(update_fields=['status', 'decision_date', 'decided_by', 'decline_reason', 'updated_at'])

        elif action == 'renew':
            if renewal.status != InsuranceRenewal.Status.ACCEPTED:
                raise ValidationError({'error': 'Renewal must be accepted to proceed.'})

            policy = renewal.policy
            new_policy = InsurancePolicy.objects.create(
                tenant=policy.tenant,
                policy_number=f'POL-{timezone.now().strftime("%Y%m%d")}-{InsurancePolicy.objects.filter(tenant=policy.tenant).count() + 1:04d}',
                policy_type=policy.policy_type,
                insurer_name=policy.insurer_name,
                insurer_branch=policy.insurer_branch,
                insurer_contact_person=policy.insurer_contact_person,
                insurer_phone=policy.insurer_phone,
                insurer_email=policy.insurer_email,
                sum_insured=renewal.quoted_sum_insured or policy.sum_insured,
                premium_amount=renewal.negotiated_premium or renewal.quoted_premium or policy.premium_amount,
                gst_amount=policy.gst_amount,
                total_premium=renewal.negotiated_premium or renewal.quoted_premium or policy.total_premium,
                start_date=policy.end_date + timezone.timedelta(days=1),
                end_date=policy.end_date + timezone.timedelta(days=365),
                payment_frequency=policy.payment_frequency,
                vehicle=policy.vehicle,
                driver=policy.driver,
                deductible_amount=policy.deductible_amount,
                coverage_details=policy.coverage_details,
                addon_covers=policy.addon_covers,
                auto_renew=policy.auto_renew,
                renewal_notice_days=policy.renewal_notice_days,
                status=InsurancePolicy.Status.ACTIVE,
                created_by=request.user,
            )

            renewal.status = InsuranceRenewal.Status.RENEWED
            renewal.renewed_at = timezone.now()
            renewal.renewed_policy = new_policy
            renewal.new_policy_number = new_policy.policy_number
            renewal.save(update_fields=['status', 'renewed_at', 'renewed_policy', 'new_policy_number', 'updated_at'])

            # Update old policy
            old_policy = renewal.policy
            old_policy.status = InsurancePolicy.Status.EXPIRED
            old_policy.last_renewal_date = timezone.localdate()
            old_policy.save(update_fields=['status', 'last_renewal_date', 'updated_at'])

            # Create premium schedule for new policy
            from .insurance import InsurancePolicyListCreate

            InsurancePolicyListCreate()._create_premium_schedule(new_policy, request.user)

        return Response({'message': f'Renewal {action} successful'})


# =============================================================================
# INSURANCE BROKER APIs
# =============================================================================


class InsuranceBrokerListCreate(APIView):
    """GET/POST /api/v1/fleet/insurance/brokers — List and create brokers."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        brokers = InsuranceBroker.objects.filter(tenant=request.tenant)

        is_active = request.query_params.get('is_active')
        if is_active is not None:
            brokers = brokers.filter(is_active=is_active.lower() == 'true')

        brokers = brokers.order_by('-created_at')

        results = []
        for b in brokers:
            results.append(
                {
                    'id': str(b.id),
                    'name': b.name,
                    'contact_person': b.contact_person,
                    'phone': b.phone,
                    'email': b.email,
                    'license_number': b.license_number,
                    'license_expiry': str(b.license_expiry) if b.license_expiry else None,
                    'commission_rate': str(b.commission_rate),
                    'is_active': b.is_active,
                    'preferred_insurers': b.preferred_insurers,
                }
            )

        return Response({'results': results})

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create brokers.')

        broker = InsuranceBroker.objects.create(
            tenant=request.tenant,
            name=request.data.get('name', '').strip(),
            contact_person=request.data.get('contact_person', '').strip(),
            phone=request.data.get('phone', '').strip(),
            email=request.data.get('email', '').strip(),
            address=request.data.get('address', '').strip(),
            license_number=request.data.get('license_number', '').strip(),
            license_expiry=request.data.get('license_expiry') or None,
            commission_rate=Decimal(str(request.data.get('commission_rate', '0'))),
            preferred_insurers=request.data.get('preferred_insurers', []),
            is_active=request.data.get('is_active', True),
            notes=request.data.get('notes', '').strip(),
            created_by=request.user,
        )

        return Response({'id': str(broker.id), 'message': 'Broker created successfully'}, status=201)


# =============================================================================
# INSURANCE DASHBOARD
# =============================================================================


class InsuranceDashboard(APIView):
    """GET /api/v1/fleet/insurance/dashboard — Insurance dashboard."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        # Policy stats
        policies = InsurancePolicy.objects.filter(tenant=request.tenant)
        active_policies = policies.filter(status=InsurancePolicy.Status.ACTIVE)
        expiring_soon = active_policies.filter(end_date__lte=timezone.localdate() + timezone.timedelta(days=30))
        expired = policies.filter(status=InsurancePolicy.Status.EXPIRED)

        # Claim stats
        claims = InsuranceClaim.objects.filter(tenant=request.tenant)
        open_claims = claims.filter(
            status__in=[
                InsuranceClaim.Status.INTIMATED,
                InsuranceClaim.Status.REGISTERED,
                InsuranceClaim.Status.DOCUMENTS_PENDING,
                InsuranceClaim.Status.UNDER_SURVEY,
                InsuranceClaim.Status.SURVEY_COMPLETED,
                InsuranceClaim.Status.APPROVED,
            ]
        )
        critical_claims = claims.filter(priority=InsuranceClaim.Priority.CRITICAL).count()

        # Settlement stats
        settlements = ClaimSettlement.objects.filter(tenant=request.tenant)
        paid_settlements = settlements.filter(status=ClaimSettlement.Status.PAID)
        pending_settlements = settlements.filter(
            status__in=[
                ClaimSettlement.Status.PENDING,
                ClaimSettlement.Status.APPROVED,
                ClaimSettlement.Status.PROCESSING,
            ]
        )

        # Premium payment stats
        premium_payments = InsurancePremiumPayment.objects.filter(tenant=request.tenant)
        overdue_payments = premium_payments.filter(
            due_date__lt=timezone.localdate(),
            status__in=[InsurancePremiumPayment.Status.PENDING, InsurancePremiumPayment.Status.PARTIAL],
        ).count()
        total_outstanding = InsurancePolicy.objects.filter(tenant=request.tenant).aggregate(Sum('outstanding_premium'))[
            'outstanding_premium__sum'
        ] or Decimal('0.00')

        # Renewal stats
        renewals = InsuranceRenewal.objects.filter(tenant=request.tenant)
        pending_renewals = renewals.filter(
            status__in=[
                InsuranceRenewal.Status.PENDING,
                InsuranceRenewal.Status.QUOTED,
                InsuranceRenewal.Status.NEGOTIATING,
                InsuranceRenewal.Status.ACCEPTED,
            ]
        )
        due_renewals = renewals.filter(renewal_due_date__lte=timezone.localdate() + timezone.timedelta(days=30))

        return Response(
            {
                'policies': {
                    'total': policies.count(),
                    'active': active_policies.count(),
                    'expiring_30d': expiring_soon.count(),
                    'expired': expired.count(),
                },
                'claims': {
                    'total': claims.count(),
                    'open': open_claims.count(),
                    'critical': critical_claims,
                    'by_type': {
                        'accident': claims.filter(claim_type=InsuranceClaim.ClaimType.ACCIDENT).count(),
                        'cargo_damage': claims.filter(claim_type=InsuranceClaim.ClaimType.CARGO_DAMAGE).count(),
                        'theft': claims.filter(claim_type=InsuranceClaim.ClaimType.THEFT).count(),
                        'third_party': claims.filter(claim_type=InsuranceClaim.ClaimType.THIRD_PARTY).count(),
                    },
                },
                'settlements': {
                    'paid': paid_settlements.count(),
                    'pending': pending_settlements.count(),
                    'total_paid_amount': str(
                        paid_settlements.aggregate(Sum('net_amount'))['net_amount__sum'] or Decimal('0.00')
                    ),
                },
                'premiums': {
                    'overdue_count': overdue_payments,
                    'total_outstanding': str(total_outstanding),
                },
                'renewals': {
                    'pending': pending_renewals.count(),
                    'due_30d': due_renewals.count(),
                },
            }
        )
