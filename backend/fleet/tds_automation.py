from decimal import Decimal

from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from audit.models import AuditLog
from vendors.models import Vendor

from .models import (
    TDSConfig,
    TDSDeduction,
    TDSReconciliation,
    TDSReturn,
    VendorTDSProfile,
)

# =============================================================================
# TDS CONFIGURATION APIs
# =============================================================================


class TDSConfigView(APIView):
    """GET/PUT /api/v1/fleet/tds/config — Manage TDS configuration."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        config, _ = TDSConfig.objects.get_or_create(tenant=request.tenant)
        return Response(
            {
                'sec_194c_enabled': config.sec_194c_enabled,
                'sec_194c_threshold': str(config.sec_194c_threshold),
                'sec_194c_aggregate_threshold': str(config.sec_194c_aggregate_threshold),
                'sec_194c_rate_individual': str(config.sec_194c_rate_individual),
                'sec_194c_rate_company': str(config.sec_194c_rate_company),
                'sec_194c_rate_transporter': str(config.sec_194c_rate_transporter),
                'sec_194j_enabled': config.sec_194j_enabled,
                'sec_194j_threshold': str(config.sec_194j_threshold),
                'sec_194j_rate': str(config.sec_194j_rate),
                'default_no_pan_rate_multiplier': str(config.default_no_pan_rate_multiplier),
                'tan_number': config.tan_number,
                'tan_name': config.tan_name,
                'auto_deduct': config.auto_deduct,
                'generate_form16a': config.generate_form16a,
                'generate_form26q': config.generate_form26q,
                'deposit_reminder_days': config.deposit_reminder_days,
                'filing_reminder_days': config.filing_reminder_days,
            }
        )

    def put(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can update TDS config.')

        config, _ = TDSConfig.objects.get_or_create(tenant=request.tenant)

        config.sec_194c_enabled = request.data.get('sec_194c_enabled', config.sec_194c_enabled)
        config.sec_194c_threshold = Decimal(str(request.data.get('sec_194c_threshold', config.sec_194c_threshold)))
        config.sec_194c_aggregate_threshold = Decimal(
            str(request.data.get('sec_194c_aggregate_threshold', config.sec_194c_aggregate_threshold))
        )
        config.sec_194c_rate_individual = Decimal(
            str(request.data.get('sec_194c_rate_individual', config.sec_194c_rate_individual))
        )
        config.sec_194c_rate_company = Decimal(
            str(request.data.get('sec_194c_rate_company', config.sec_194c_rate_company))
        )
        config.sec_194c_rate_transporter = Decimal(
            str(request.data.get('sec_194c_rate_transporter', config.sec_194c_rate_transporter))
        )
        config.sec_194j_enabled = request.data.get('sec_194j_enabled', config.sec_194j_enabled)
        config.sec_194j_threshold = Decimal(str(request.data.get('sec_194j_threshold', config.sec_194j_threshold)))
        config.sec_194j_rate = Decimal(str(request.data.get('sec_194j_rate', config.sec_194j_rate)))
        config.default_no_pan_rate_multiplier = Decimal(
            str(request.data.get('default_no_pan_rate_multiplier', config.default_no_pan_rate_multiplier))
        )
        config.tan_number = request.data.get('tan_number', config.tan_number).strip()
        config.tan_name = request.data.get('tan_name', config.tan_name).strip()
        config.auto_deduct = request.data.get('auto_deduct', config.auto_deduct)
        config.generate_form16a = request.data.get('generate_form16a', config.generate_form16a)
        config.generate_form26q = request.data.get('generate_form26q', config.generate_form26q)
        config.deposit_reminder_days = int(request.data.get('deposit_reminder_days', config.deposit_reminder_days))
        config.filing_reminder_days = int(request.data.get('filing_reminder_days', config.filing_reminder_days))
        config.save()

        return Response({'message': 'TDS configuration updated successfully'})


# =============================================================================
# VENDOR TDS PROFILE APIs
# =============================================================================


class VendorTDSProfileListCreate(APIView):
    """GET/POST /api/v1/fleet/tds/vendor-profiles — List and create vendor TDS profiles."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        profiles = VendorTDSProfile.objects.filter(tenant=request.tenant).select_related('vendor')

        pan_status = request.query_params.get('pan_status')
        is_transporter = request.query_params.get('is_transporter')
        search = request.query_params.get('search')

        if pan_status:
            profiles = profiles.filter(pan_status=pan_status)
        if is_transporter is not None:
            profiles = profiles.filter(is_transporter=is_transporter.lower() == 'true')
        if search:
            profiles = profiles.filter(
                Q(vendor__name__icontains=search) | Q(pan_number__icontains=search) | Q(vendor__gstin__icontains=search)
            )

        profiles = profiles.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = profiles.count()
        items = profiles[start:end]

        results = []
        for p in items:
            results.append(
                {
                    'id': str(p.id),
                    'vendor_id': str(p.vendor_id),
                    'vendor_name': p.vendor.name,
                    'vendor_gstin': p.vendor.gstin,
                    'vendor_type': p.vendor_type,
                    'pan_number': p.pan_number,
                    'pan_status': p.pan_status,
                    'is_transporter': p.is_transporter,
                    'transporter_category': p.transporter_category,
                    'default_tds_section': p.default_tds_section,
                    'custom_rate': str(p.custom_rate) if p.custom_rate else None,
                    'is_lower_deduction': p.is_lower_deduction,
                    'lower_deduction_cert_number': p.lower_deduction_cert_number,
                    'lower_deduction_valid_till': str(p.lower_deduction_valid_till)
                    if p.lower_deduction_valid_till
                    else None,
                    'is_blacklisted': p.is_blacklisted,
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
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can create vendor TDS profiles.')

        vendor_id = request.data.get('vendor_id')
        if not vendor_id:
            raise ValidationError({'vendor_id': 'Vendor is required.'})

        vendor = get_object_or_404(Vendor.objects.filter(tenant=request.tenant), id=vendor_id)

        # Check if profile already exists
        existing = VendorTDSProfile.objects.filter(tenant=request.tenant, vendor=vendor).first()
        if existing:
            raise ValidationError({'vendor_id': 'TDS profile already exists for this vendor.'})

        profile = VendorTDSProfile.objects.create(
            tenant=request.tenant,
            vendor=vendor,
            vendor_type=request.data.get('vendor_type', 'INDIVIDUAL'),
            pan_number=request.data.get('pan_number', '').strip().upper(),
            pan_status=request.data.get('pan_status', 'NOT_PROVIDED'),
            default_tds_section=request.data.get('default_tds_section', '194C'),
            custom_rate=Decimal(str(request.data['custom_rate'])) if request.data.get('custom_rate') else None,
            is_lower_deduction=request.data.get('is_lower_deduction', False),
            lower_deduction_cert_number=request.data.get('lower_deduction_cert_number', '').strip(),
            lower_deduction_valid_till=request.data.get('lower_deduction_valid_till') or None,
            is_transporter=request.data.get('is_transporter', False),
            transporter_category=request.data.get('transporter_category', '').strip(),
            notes=request.data.get('notes', '').strip(),
            created_by=request.user,
        )

        return Response({'id': str(profile.id), 'message': 'Vendor TDS profile created successfully'}, status=201)


class VendorTDSProfileDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/tds/vendor-profiles/<profile_id> — Manage vendor TDS profile."""

    permission_classes = [HasTenantMembership]

    def get(self, request, profile_id):
        profile = get_object_or_404(
            VendorTDSProfile.objects.select_related('vendor').filter(tenant=request.tenant),
            id=profile_id,
        )
        return Response(
            {
                'id': str(profile.id),
                'vendor_id': str(profile.vendor_id),
                'vendor_name': profile.vendor.name,
                'vendor_gstin': profile.vendor.gstin,
                'vendor_type': profile.vendor_type,
                'pan_number': profile.pan_number,
                'pan_status': profile.pan_status,
                'pan_verified_at': profile.pan_verified_at.isoformat() if profile.pan_verified_at else None,
                'default_tds_section': profile.default_tds_section,
                'custom_rate': str(profile.custom_rate) if profile.custom_rate else None,
                'is_lower_deduction': profile.is_lower_deduction,
                'lower_deduction_cert_number': profile.lower_deduction_cert_number,
                'lower_deduction_valid_till': str(profile.lower_deduction_valid_till)
                if profile.lower_deduction_valid_till
                else None,
                'is_transporter': profile.is_transporter,
                'transporter_category': profile.transporter_category,
                'is_blacklisted': profile.is_blacklisted,
                'blacklist_reason': profile.blacklist_reason,
            }
        )

    def put(self, request, profile_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can update vendor TDS profiles.')

        profile = get_object_or_404(VendorTDSProfile.objects.filter(tenant=request.tenant), id=profile_id)

        action = request.data.get('action')
        if action == 'verify_pan':
            if not profile.pan_number:
                raise ValidationError({'pan_number': 'PAN number required for verification.'})
            # In production, integrate with NSDL/Protean API
            profile.pan_status = VendorTDSProfile.PANStatus.VALID
            profile.pan_verified_at = timezone.now()
            profile.save(update_fields=['pan_status', 'pan_verified_at', 'updated_at'])
            return Response({'message': 'PAN verified successfully'})

        elif action == 'blacklist':
            profile.is_blacklisted = True
            profile.blacklist_reason = request.data.get('blacklist_reason', '').strip()
            profile.save(update_fields=['is_blacklisted', 'blacklist_reason', 'updated_at'])
            return Response({'message': 'Vendor blacklisted'})

        elif action == 'unblacklist':
            profile.is_blacklisted = False
            profile.blacklist_reason = ''
            profile.save(update_fields=['is_blacklisted', 'blacklist_reason', 'updated_at'])
            return Response({'message': 'Vendor removed from blacklist'})

        # Regular update
        profile.vendor_type = request.data.get('vendor_type', profile.vendor_type)
        profile.pan_number = request.data.get('pan_number', profile.pan_number).strip().upper()
        profile.pan_status = request.data.get('pan_status', profile.pan_status)
        profile.default_tds_section = request.data.get('default_tds_section', profile.default_tds_section)
        profile.custom_rate = (
            Decimal(str(request.data['custom_rate'])) if request.data.get('custom_rate') else profile.custom_rate
        )
        profile.is_lower_deduction = request.data.get('is_lower_deduction', profile.is_lower_deduction)
        profile.lower_deduction_cert_number = request.data.get(
            'lower_deduction_cert_number', profile.lower_deduction_cert_number
        ).strip()
        profile.lower_deduction_valid_till = (
            request.data.get('lower_deduction_valid_till') or profile.lower_deduction_valid_till
        )
        profile.is_transporter = request.data.get('is_transporter', profile.is_transporter)
        profile.transporter_category = request.data.get('transporter_category', profile.transporter_category).strip()
        profile.notes = request.data.get('notes', profile.notes).strip()
        profile.save()

        return Response({'message': 'Vendor TDS profile updated successfully'})

    def delete(self, request, profile_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can delete vendor TDS profiles.')

        profile = get_object_or_404(VendorTDSProfile.objects.filter(tenant=request.tenant), id=profile_id)
        if profile.tds_deductions.exists():
            raise ValidationError({'error': 'Cannot delete profile with TDS deductions. Deactivate vendor instead.'})
        profile.delete()
        return Response({'message': 'Vendor TDS profile deleted successfully'})


# =============================================================================
# TDS DEDUCTION APIs
# =============================================================================


class TDSDeductionListCreate(APIView):
    """GET/POST /api/v1/fleet/tds/deductions — List and create TDS deductions."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        deductions = TDSDeduction.objects.filter(tenant=request.tenant).select_related(
            'vendor_tds_profile__vendor', 'source_invoice', 'source_payment'
        )

        vendor_id = request.query_params.get('vendor_id')
        status = request.query_params.get('status')
        tds_section = request.query_params.get('tds_section')
        financial_year = request.query_params.get('financial_year')
        quarter = request.query_params.get('quarter')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if vendor_id:
            deductions = deductions.filter(vendor_tds_profile_id=vendor_id)
        if status:
            deductions = deductions.filter(status=status)
        if tds_section:
            deductions = deductions.filter(tds_section=tds_section)
        if financial_year:
            deductions = deductions.filter(financial_year=financial_year)
        if quarter:
            deductions = deductions.filter(quarter=quarter)
        if date_from:
            deductions = deductions.filter(payment_date__gte=date_from)
        if date_to:
            deductions = deductions.filter(payment_date__lte=date_to)

        deductions = deductions.order_by('-payment_date')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = deductions.count()
        items = deductions[start:end]

        results = []
        for d in items:
            results.append(
                {
                    'id': str(d.id),
                    'vendor_id': str(d.vendor_tds_profile_id),
                    'vendor_name': d.vendor_tds_profile.vendor.name,
                    'vendor_pan': d.vendor_tds_profile.pan_number,
                    'payment_reference': d.payment_reference,
                    'payment_date': str(d.payment_date),
                    'payment_amount': str(d.payment_amount),
                    'payment_type': d.payment_type,
                    'tds_section': d.tds_section,
                    'tds_rate': str(d.tds_rate),
                    'tdsable_amount': str(d.tdsable_amount),
                    'tds_amount': str(d.tds_amount),
                    'surcharge_amount': str(d.surcharge_amount),
                    'health_cess_amount': str(d.health_cess_amount),
                    'total_tds': str(d.total_tds),
                    'net_payment': str(d.net_payment),
                    'status': d.status,
                    'financial_year': d.financial_year,
                    'quarter': d.quarter,
                    'deposited_at': d.deposited_at.isoformat() if d.deposited_at else None,
                    'form16a_generated': d.form16a_generated,
                    'form16a_number': d.form16a_number,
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
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can create TDS deductions.')

        vendor_profile_id = request.data.get('vendor_profile_id')
        if not vendor_profile_id:
            raise ValidationError({'vendor_profile_id': 'Vendor TDS profile is required.'})

        vendor_profile = get_object_or_404(
            VendorTDSProfile.objects.filter(tenant=request.tenant),
            id=vendor_profile_id,
        )

        # Auto-calculate TDS if config enabled
        config = TDSConfig.objects.filter(tenant=request.tenant).first()

        payment_amount = Decimal(str(request.data.get('payment_amount', '0')))
        payment_date = request.data.get('payment_date', timezone.localdate())
        payment_type = request.data.get('payment_type', 'CONTRACTOR')

        # Determine TDS section
        tds_section = request.data.get('tds_section', vendor_profile.default_tds_section)

        # Calculate rate
        if vendor_profile.custom_rate:
            rate = vendor_profile.custom_rate
        elif (
            vendor_profile.is_lower_deduction
            and vendor_profile.lower_deduction_valid_till
            and vendor_profile.lower_deduction_valid_till >= timezone.localdate()
        ):
            rate = vendor_profile.custom_rate or Decimal('0')
        elif vendor_profile.pan_status == VendorTDSProfile.PANStatus.NOT_PROVIDED:
            # Section 206AA - 2x rate
            if tds_section == '194C':
                rate = (
                    TDSConfig.objects.filter(tenant=request.tenant).first().sec_194c_rate_transporter
                    * TDSConfig.objects.filter(tenant=request.tenant).first().default_no_pan_rate_multiplier
                )
            else:
                rate = Decimal('20.00')  # Default 20% for no PAN
        # Standard rates
        elif tds_section == '194C':
            if vendor_profile.vendor_type in ['INDIVIDUAL', 'HUF']:
                rate = TDSConfig.objects.filter(tenant=request.tenant).first().sec_194c_rate_individual
            elif vendor_profile.is_transporter:
                rate = TDSConfig.objects.filter(tenant=request.tenant).first().sec_194c_rate_transporter
            else:
                rate = TDSConfig.objects.filter(tenant=request.tenant).first().sec_194c_rate_company
        elif tds_section == '194J':
            rate = TDSConfig.objects.filter(tenant=request.tenant).first().sec_194j_rate
        else:
            rate = Decimal('0')

        # Apply custom rate if set
        if vendor_profile.custom_rate:
            rate = vendor_profile.custom_rate

        # Calculate TDS
        tdsable_amount = Decimal(str(request.data.get('tdsable_amount', payment_amount)))
        tds_amount = (tdsable_amount * rate / Decimal('100')).quantize(Decimal('0.01'))

        # Surcharge and cess (simplified)
        surcharge = Decimal('0')
        cess = Decimal('0')
        if tds_amount > Decimal('1000000'):
            surcharge = (tds_amount * Decimal('0.10')).quantize(Decimal('0.01'))  # 10% surcharge
        if tds_amount > Decimal('5000000'):
            surcharge = (tds_amount * Decimal('0.15')).quantize(Decimal('0.01'))  # 15% surcharge
        health_cess = (tds_amount * Decimal('0.04')).quantize(Decimal('0.01'))  # 4% health & education cess

        total_tds = tds_amount + surcharge + health_cess
        net_payment = Decimal(str(request.data.get('payment_amount'))) - total_tds

        # Check threshold
        fy_start = timezone.datetime(
            timezone.now().year - 1 if timezone.now().month < 4 else timezone.now().year, 4, 1
        ).date()
        fy_end = fy_start + timezone.timedelta(days=365)
        aggregate_fy = TDSDeduction.objects.filter(
            tenant=request.tenant,
            vendor_tds_profile_id=vendor_profile_id,
            payment_date__gte=fy_start,
            payment_date__lte=fy_end,
        ).aggregate(total=Sum('tdsable_amount'))['total'] or Decimal('0')

        config_obj = TDSConfig.objects.filter(tenant=request.tenant).first()
        threshold = config_obj.sec_194c_aggregate_threshold if config_obj else Decimal('100000')
        is_threshold_exceeded = (aggregate_fy + tdsable_amount) > threshold

        deduction = TDSDeduction.objects.create(
            tenant=request.tenant,
            vendor_tds_profile=vendor_profile,
            payment_reference=request.data.get('payment_reference', '').strip(),
            payment_date=request.data.get('payment_date', payment_date),
            payment_amount=Decimal(str(request.data.get('payment_amount', '0'))),
            payment_type=payment_type,
            tds_section=tds_section,
            tds_rate=rate,
            tdsable_amount=tdsable_amount,
            tds_amount=tds_amount,
            surcharge_amount=surcharge,
            health_cess_amount=health_cess,
            total_tds=total_tds,
            net_payment=net_payment,
            is_threshold_exceeded=is_threshold_exceeded,
            aggregate_fy_amount=aggregate_fy + tdsable_amount,
            status=TDSDeduction.Status.DEDUCTED
            if config_obj and config_obj.auto_deduct
            else TDSDeduction.Status.PENDING,
            deducted_at=timezone.now() if config_obj and config_obj.auto_deduct else None,
            financial_year=request.data.get('financial_year', f'{timezone.now().year}-{timezone.now().year + 1}'[2:]),
            quarter=request.data.get('quarter', 'Q1'),
            created_by=request.user,
        )

        # Auto-create Form 16A if enabled
        if config_obj and config_obj.generate_form16a and deduction.status == TDSDeduction.Status.DEDUCTED:
            deduction.form16a_generated = True
            deduction.form16a_number = f'16A-{timezone.now().strftime("%Y%m%d")}-{TDSDeduction.objects.filter(tenant=request.tenant).count():04d}'
            deduction.form16a_generated_at = timezone.now()
            deduction.save(update_fields=['form16a_generated', 'form16a_number', 'form16a_generated_at'])

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='TDS_DEDUCTION_CREATED',
            object_type='TDSDeduction',
            object_id=str(deduction.id),
            metadata={
                'vendor_name': deduction.vendor_tds_profile.vendor.name,
                'tds_amount': str(deduction.tds_amount),
                'tds_section': deduction.tds_section,
            },
        )

        return Response(
            {
                'id': str(deduction.id),
                'tds_amount': str(deduction.tds_amount),
                'total_tds': str(deduction.total_tds),
                'net_payment': str(deduction.net_payment),
                'status': deduction.status,
                'message': 'TDS deduction created successfully',
            },
            status=201,
        )


class TDSDeductionDetail(APIView):
    """GET/PUT /api/v1/fleet/tds/deductions/<deduction_id> — Manage TDS deduction."""

    permission_classes = [HasTenantMembership]

    def get(self, request, deduction_id):
        deduction = get_object_or_404(
            TDSDeduction.objects.select_related(
                'vendor_tds_profile__vendor', 'source_invoice', 'source_payment'
            ).filter(tenant=request.tenant),
            id=deduction_id,
        )

        return Response(
            {
                'id': str(deduction.id),
                'vendor_id': str(deduction.vendor_tds_profile_id),
                'vendor_name': deduction.vendor_tds_profile.vendor.name,
                'vendor_pan': deduction.vendor_tds_profile.pan_number,
                'payment_reference': deduction.payment_reference,
                'payment_date': str(deduction.payment_date),
                'payment_amount': str(deduction.payment_amount),
                'payment_type': deduction.payment_type,
                'tds_section': deduction.tds_section,
                'tds_rate': str(deduction.tds_rate),
                'tdsable_amount': str(deduction.tdsable_amount),
                'tds_amount': str(deduction.tds_amount),
                'surcharge_amount': str(deduction.surcharge_amount),
                'health_cess_amount': str(deduction.health_cess_amount),
                'total_tds': str(deduction.total_tds),
                'net_payment': str(deduction.net_payment),
                'is_threshold_exceeded': deduction.is_threshold_exceeded,
                'aggregate_fy_amount': str(deduction.aggregate_fy_amount),
                'status': deduction.status,
                'financial_year': deduction.financial_year,
                'quarter': deduction.quarter,
                'deducted_at': deduction.deducted_at.isoformat() if deduction.deducted_at else None,
                'deposited_at': deduction.deposited_at.isoformat() if deduction.deposited_at else None,
                'deposited_challan_number': deduction.deposited_challan_number,
                'deposited_bsr_code': deduction.deposited_bsr_code,
                'filed_at': deduction.filed_at.isoformat() if deduction.filed_at else None,
                'form16a_generated': deduction.form16a_generated,
                'form16a_number': deduction.form16a_number,
                'form16a_generated_at': deduction.form16a_generated_at.isoformat()
                if deduction.form16a_generated_at
                else None,
                'error_message': deduction.error_message,
            }
        )

    def put(self, request, deduction_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can update TDS deductions.')

        deduction = get_object_or_404(TDSDeduction.objects.filter(tenant=request.tenant), id=deduction_id)

        action = request.data.get('action')
        if action == 'deposit':
            if deduction.status not in [TDSDeduction.Status.DEDUCTED, TDSDeduction.Status.PENDING]:
                raise ValidationError({'error': 'Only deducted/pending TDS can be marked as deposited.'})
            deduction.status = TDSDeduction.Status.DEPOSITED
            deduction.deposited_at = timezone.now()
            deduction.deposited_challan_number = request.data.get('challan_number', '').strip()
            deduction.deposited_bsr_code = request.data.get('bsr_code', '').strip()
            deduction.save(
                update_fields=['status', 'deposited_at', 'deposited_challan_number', 'deposited_bsr_code', 'updated_at']
            )

        elif action == 'file_return':
            if deduction.status != TDSDeduction.Status.DEPOSITED:
                raise ValidationError({'error': 'Only deposited TDS can be marked as filed.'})
            deduction.status = TDSDeduction.Status.FILED
            deduction.filed_at = timezone.now()
            deduction.return_ack_number = request.data.get('ack_number', '').strip()
            deduction.save(update_fields=['status', 'filed_at', 'return_ack_number', 'updated_at'])

        elif action == 'generate_form16a':
            if not deduction.form16a_generated:
                deduction.form16a_generated = True
                deduction.form16a_number = f'16A-{timezone.now().strftime("%Y%m%d")}-{TDSDeduction.objects.filter(tenant=request.tenant).count():04d}'
                deduction.form16a_generated_at = timezone.now()
                deduction.save(
                    update_fields=['form16a_generated', 'form16a_number', 'form16a_generated_at', 'updated_at']
                )
            else:
                raise ValidationError({'error': 'Form 16A already generated.'})

        elif action == 'reverse':
            if deduction.status not in [TDSDeduction.Status.DEDUCTED, TDSDeduction.Status.DEPOSITED]:
                raise ValidationError({'error': 'Only deducted/deposited TDS can be reversed.'})
            deduction.status = TDSDeduction.Status.REVERSED
            deduction.save(update_fields=['status', 'updated_at'])

        else:
            # Regular update
            deduction.payment_reference = request.data.get('payment_reference', deduction.payment_reference).strip()
            deduction.payment_amount = Decimal(str(request.data.get('payment_amount', deduction.payment_amount)))
            deduction.tdsable_amount = Decimal(str(request.data.get('tdsable_amount', deduction.tdsable_amount)))
            deduction.tds_rate = Decimal(str(request.data.get('tds_rate', deduction.tds_rate)))
            deduction.tds_amount = Decimal(str(request.data.get('tds_amount', deduction.tds_amount)))
            deduction.surcharge_amount = Decimal(str(request.data.get('surcharge_amount', deduction.surcharge_amount)))
            deduction.health_cess_amount = Decimal(
                str(request.data.get('health_cess_amount', deduction.health_cess_amount))
            )
            deduction.total_tds = Decimal(str(request.data.get('total_tds', deduction.total_tds)))
            deduction.net_payment = Decimal(str(request.data.get('net_payment', deduction.net_payment)))
            deduction.save(
                update_fields=[
                    'payment_reference',
                    'payment_amount',
                    'tdsable_amount',
                    'tds_rate',
                    'tds_amount',
                    'surcharge_amount',
                    'health_cess_amount',
                    'total_tds',
                    'net_payment',
                    'updated_at',
                ]
            )

        return Response({'message': 'TDS deduction updated successfully'})

    def delete(self, request, deduction_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can delete TDS deductions.')

        deduction = get_object_or_404(TDSDeduction.objects.filter(tenant=request.tenant), id=deduction_id)
        if deduction.status in [TDSDeduction.Status.DEPOSITED, TDSDeduction.Status.FILED]:
            raise ValidationError({'error': 'Cannot delete deposited/filed TDS. Reverse instead.'})
        deduction.delete()
        return Response({'message': 'TDS deduction deleted successfully'})


# =============================================================================
# TDS RETURN APIs
# =============================================================================


class TDSReturnListCreate(APIView):
    """GET/POST /api/v1/fleet/tds/returns — List and create TDS returns."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        returns = TDSReturn.objects.filter(tenant=request.tenant).order_by('-financial_year', '-quarter')

        form_type = request.query_params.get('form_type')
        status = request.query_params.get('status')
        financial_year = request.query_params.get('financial_year')
        quarter = request.query_params.get('quarter')

        if form_type:
            returns = returns.filter(form_type=form_type)
        if status:
            returns = returns.filter(status=status)
        if financial_year:
            returns = returns.filter(financial_year=financial_year)
        if quarter:
            returns = returns.filter(quarter=quarter)

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = returns.count()
        items = returns[start:end]

        results = []
        for r in items:
            results.append(
                {
                    'id': str(r.id),
                    'form_type': r.form_type,
                    'financial_year': r.financial_year,
                    'quarter': r.quarter,
                    'return_period_start': str(r.return_period_start),
                    'return_period_end': str(r.return_period_end),
                    'due_date': str(r.due_date),
                    'total_deductions': r.total_deductions,
                    'total_tds_amount': str(r.total_tds_amount),
                    'total_deductees': r.total_deductees,
                    'status': r.status,
                    'submitted_at': r.submitted_at.isoformat() if r.submitted_at else None,
                    'ack_number': r.ack_number,
                    'ack_date': r.ack_date.isoformat() if r.ack_date else None,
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
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can create TDS returns.')

        form_type = request.data.get('form_type', '26Q')
        financial_year = request.data.get('financial_year')
        quarter = request.data.get('quarter')

        if not financial_year or not quarter:
            raise ValidationError({'error': 'financial_year and quarter are required.'})

        # Calculate period
        quarter_map = {'Q1': (4, 1), 'Q2': (7, 1), 'Q3': (10, 1), 'Q4': (1, 1)}
        fy_start_year = int(financial_year.split('-')[0])
        q_start_month, q_start_day = quarter_map.get(quarter, (4, 1))
        period_start = timezone.datetime(
            fy_start_year if q_start_month >= 4 else fy_start_year + 1, q_start_month, q_start_day
        ).date()
        q_end_month = (q_start_month + 2) % 12 or 12
        q_end_year = fy_start_year if q_end_month >= 4 else fy_start_year + 1
        period_end = timezone.datetime(q_end_year, q_end_month, 1).replace(day=28) + timezone.timedelta(days=4)
        period_end = period_end.replace(day=1) - timezone.timedelta(days=1)
        period_end = period_end.date()

        # Calculate due date (31st of month following quarter)
        due_month = (q_end_month % 12) + 1
        due_year = q_end_year if due_month > 1 else q_end_year + 1
        due_date = timezone.datetime(due_year, due_month, 31).date()

        # Get deductions for this quarter
        deductions = TDSDeduction.objects.filter(
            tenant=request.tenant,
            financial_year=financial_year,
            quarter=quarter,
            status__in=['DEDUCTED', 'DEPOSITED', 'FILED'],
        )

        return_obj = TDSReturn.objects.create(
            tenant=request.tenant,
            form_type=form_type,
            financial_year=financial_year,
            quarter=quarter,
            return_period_start=period_start,
            return_period_end=period_end,
            due_date=due_date,
            total_deductions=deductions.count(),
            total_tds_amount=deductions.aggregate(Sum('total_tds'))['total_tds__sum'] or Decimal('0.00'),
            total_deductees=deductions.values('vendor_tds_profile').distinct().count(),
            status=TDSReturn.Status.DRAFT,
            created_by=request.user,
        )

        return Response({'id': str(return_obj.id), 'message': 'TDS return created successfully'}, status=201)


class TDSReturnDetail(APIView):
    """GET/PUT /api/v1/fleet/tds/returns/<return_id> — Manage TDS return."""

    permission_classes = [HasTenantMembership]

    def get(self, request, return_id):
        ret = get_object_or_404(TDSReturn.objects.filter(tenant=request.tenant), id=return_id)
        return Response(
            {
                'id': str(ret.id),
                'form_type': ret.form_type,
                'financial_year': ret.financial_year,
                'quarter': ret.quarter,
                'return_period_start': str(ret.return_period_start),
                'return_period_end': str(ret.return_period_end),
                'due_date': str(ret.due_date),
                'total_deductions': ret.total_deductions,
                'total_tds_amount': str(ret.total_tds_amount),
                'total_deductees': ret.total_deductees,
                'status': ret.status,
                'fvu_generated_at': ret.fvu_generated_at.isoformat() if ret.fvu_generated_at else None,
                'submitted_at': ret.submitted_at.isoformat() if ret.submitted_at else None,
                'ack_number': ret.ack_number,
                'ack_date': ret.ack_date.isoformat() if ret.ack_date else None,
                'token_number': ret.token_number,
                'rejection_reason': ret.rejection_reason,
            }
        )

    def put(self, request, return_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can update TDS returns.')

        ret = get_object_or_404(TDSReturn.objects.filter(tenant=request.tenant), id=return_id)

        action = request.data.get('action')
        if action == 'generate_fvu':
            if ret.status != TDSReturn.Status.DRAFT:
                raise ValidationError({'error': 'Only draft returns can generate FVU.'})
            # In production, integrate with NSDL RPU
            ret.status = TDSReturn.Status.VALIDATED
            ret.fvu_generated_at = timezone.now()
            ret.save(update_fields=['status', 'fvu_generated_at', 'updated_at'])

        elif action == 'submit':
            if ret.status not in [TDSReturn.Status.DRAFT, TDSReturn.Status.VALIDATED]:
                raise ValidationError({'error': 'Only draft/validated returns can be submitted.'})
            # In production, submit to TIN
            ret.status = TDSReturn.Status.SUBMITTED
            ret.submitted_at = timezone.now()
            ret.submitted_by = request.user
            ret.token_number = request.data.get('token_number', '').strip()
            ret.save(update_fields=['status', 'submitted_at', 'submitted_by', 'token_number', 'updated_at'])

        elif action == 'acknowledge':
            ret.ack_number = request.data.get('ack_number', '').strip()
            ret.ack_date = timezone.now()
            ret.status = TDSReturn.Status.ACCEPTED
            ret.save(update_fields=['ack_number', 'ack_date', 'status', 'updated_at'])

        elif action == 'reject':
            ret.status = TDSReturn.Status.REJECTED
            ret.rejection_reason = request.data.get('rejection_reason', '').strip()
            ret.save(update_fields=['status', 'rejection_reason', 'updated_at'])

        elif action == 'file_correction':
            if ret.status != TDSReturn.Status.REJECTED:
                raise ValidationError({'error': 'Only rejected returns can be corrected.'})
            # Create correction return
            new_return = TDSReturn.objects.create(
                tenant=request.tenant,
                form_type=ret.form_type,
                financial_year=ret.financial_year,
                quarter=ret.quarter,
                return_period_start=ret.return_period_start,
                return_period_end=ret.return_period_end,
                due_date=ret.due_date,
                status=TDSReturn.Status.DRAFT,
                original_return=ret,
                created_by=request.user,
            )
            ret.correction_filed = True
            ret.save(update_fields=['correction_filed', 'updated_at'])
            return Response({'id': str(new_return.id), 'message': 'Correction return created'})

        return Response({'message': 'TDS return updated successfully'})


# =============================================================================
# TDS RECONCILIATION APIs
# =============================================================================


class TDSReconciliationListCreate(APIView):
    """GET/POST /api/v1/fleet/tds/reconciliation — List and create TDS reconciliations."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        reconciliations = TDSReconciliation.objects.filter(tenant=request.tenant).select_related(
            'vendor_tds_profile__vendor', 'matched_by'
        )

        vendor_id = request.query_params.get('vendor_id')
        financial_year = request.query_params.get('financial_year')
        quarter = request.query_params.get('quarter')
        status = request.query_params.get('status')

        if vendor_id:
            reconciliations = reconciliations.filter(vendor_tds_profile_id=vendor_id)
        if financial_year:
            reconciliations = reconciliations.filter(financial_year=financial_year)
        if quarter:
            reconciliations = reconciliations.filter(quarter=quarter)
        if status:
            reconciliations = reconciliations.filter(status=status)

        reconciliations = reconciliations.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = reconciliations.count()
        items = reconciliations[start:end]

        results = []
        for r in items:
            results.append(
                {
                    'id': str(r.id),
                    'vendor_id': str(r.vendor_tds_profile_id),
                    'vendor_name': r.vendor_tds_profile.vendor.name,
                    'vendor_pan': r.vendor_tds_profile.pan_number,
                    'financial_year': r.financial_year,
                    'quarter': r.quarter,
                    'book_tds_amount': str(r.book_tds_amount),
                    'traces_tds_amount': str(r.traces_tds_amount),
                    'difference_amount': str(r.difference_amount),
                    'difference_count': r.difference_count,
                    'status': r.status,
                    'matched_at': r.matched_at.isoformat() if r.matched_at else None,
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
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can create reconciliations.')

        vendor_id = request.data.get('vendor_id')
        financial_year = request.data.get('financial_year')
        quarter = request.data.get('quarter')

        if not vendor_id or not financial_year or not quarter:
            raise ValidationError({'error': 'vendor_id, financial_year, and quarter required.'})

        vendor = get_object_or_404(VendorTDSProfile.objects.filter(tenant=request.tenant), id=vendor_id)

        # Get book records
        book_deductions = TDSDeduction.objects.filter(
            tenant=request.tenant,
            vendor_tds_profile=vendor,
            financial_year=financial_year,
            quarter=quarter,
            status__in=['DEDUCTED', 'DEPOSITED', 'FILED'],
        )
        book_amount = book_deductions.aggregate(Sum('total_tds'))['total_tds__sum'] or Decimal('0.00')
        book_count = book_deductions.count()

        # In production, fetch 26AS/Traces data
        traces_amount = Decimal(str(request.data.get('traces_amount', '0')))
        traces_count = int(request.data.get('traces_count', '0'))

        reconciliation = TDSReconciliation.objects.create(
            tenant=request.tenant,
            vendor_tds_profile=vendor,
            financial_year=financial_year,
            quarter=quarter,
            book_tds_amount=book_amount,
            book_deductions_count=book_count,
            traces_tds_amount=traces_amount,
            traces_deductions_count=traces_count,
            difference_amount=book_amount - traces_amount,
            difference_count=book_count - traces_count,
            status=TDSReconciliation.Status.MATCHED
            if book_amount == traces_amount and book_count == traces_count
            else TDSReconciliation.Status.MISMATCH,
            created_by=request.user,
        )

        return Response({'id': str(reconciliation.id), 'message': 'Reconciliation created successfully'}, status=201)


class TDSReconciliationMatch(APIView):
    """POST /api/v1/fleet/tds/reconciliation/<reconciliation_id>/match — Mark reconciliation as matched."""

    permission_classes = [HasTenantMembership]

    def post(self, request, reconciliation_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can match reconciliations.')

        reconciliation = get_object_or_404(
            TDSReconciliation.objects.filter(tenant=request.tenant), id=reconciliation_id
        )

        reconciliation.status = TDSReconciliation.Status.MATCHED
        reconciliation.matched_at = timezone.now()
        reconciliation.matched_by = request.user
        reconciliation.notes = request.data.get('notes', '').strip()
        reconciliation.save(update_fields=['status', 'matched_at', 'matched_by', 'notes', 'updated_at'])

        return Response({'message': 'Reconciliation marked as matched'})


# =============================================================================
# TDS DASHBOARD
# =============================================================================


class TDSDashboard(APIView):
    """GET /api/v1/fleet/tds/dashboard — TDS compliance dashboard."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        # Config
        config, _ = TDSConfig.objects.get_or_create(tenant=request.tenant)

        # Vendor stats
        vendors = VendorTDSProfile.objects.filter(tenant=request.tenant)
        total_vendors = vendors.count()
        pan_valid = vendors.filter(pan_status=VendorTDSProfile.PANStatus.VALID).count()
        pan_missing = vendors.filter(pan_status=VendorTDSProfile.PANStatus.NOT_PROVIDED).count()
        transporters = vendors.filter(is_transporter=True).count()
        blacklisted = vendors.filter(is_blacklisted=True).count()

        # Deduction stats (current FY)
        fy_start = timezone.datetime(
            timezone.now().year - 1 if timezone.now().month < 4 else timezone.now().year, 4, 1
        ).date()
        fy_end = fy_start + timezone.timedelta(days=365)

        deductions = TDSDeduction.objects.filter(
            tenant=request.tenant,
            payment_date__gte=fy_start,
            payment_date__lte=fy_end,
        )
        total_deducted = deductions.aggregate(Sum('total_tds'))['total_tds__sum'] or Decimal('0.00')
        pending_deposit = deductions.filter(status__in=['DEDUCTED', 'PENDING']).aggregate(Sum('total_tds'))[
            'total_tds__sum'
        ] or Decimal('0.00')
        deposited = deductions.filter(status='DEPOSITED').aggregate(Sum('total_tds'))['total_tds__sum'] or Decimal(
            '0.00'
        )
        filed = deductions.filter(status='FILED').aggregate(Sum('total_tds'))['total_tds__sum'] or Decimal('0.00')

        # Return stats
        returns = TDSReturn.objects.filter(tenant=request.tenant)
        returns_draft = returns.filter(status='DRAFT').count()
        returns_submitted = returns.filter(status__in=['SUBMITTED', 'ACCEPTED']).count()
        returns_overdue = returns.filter(status__in=['DRAFT', 'VALIDATED'], due_date__lt=timezone.localdate()).count()

        # Reconciliation stats
        reconciliations = TDSReconciliation.objects.filter(tenant=request.tenant)
        matched = reconciliations.filter(status='MATCHED').count()
        mismatched = reconciliations.filter(status='MISMATCH').count()
        pending_recon = reconciliations.filter(status='PENDING').count()

        # Threshold alerts
        threshold_exceeded = (
            TDSDeduction.objects.filter(
                tenant=request.tenant,
                is_threshold_exceeded=True,
                payment_date__gte=fy_start,
            )
            .values('vendor_tds_profile__vendor__name')
            .distinct()
            .count()
        )

        # Upcoming deposit due dates (next 7 days)
        from datetime import timedelta

        next_week = timezone.localdate() + timedelta(days=7)
        upcoming_deposits = TDSDeduction.objects.filter(
            tenant=request.tenant,
            status='DEDUCTED',
            payment_date__gte=fy_start,
        ).count()  # Simplified

        return Response(
            {
                'config': {
                    'tan_number': config.tan_number,
                    'auto_deduct': config.auto_deduct,
                    'sec_194c_rate_transporter': str(config.sec_194c_rate_transporter),
                },
                'vendors': {
                    'total': total_vendors,
                    'pan_valid': pan_valid,
                    'pan_missing': pan_missing,
                    'transporters': transporters,
                    'blacklisted': blacklisted,
                },
                'deductions_fy': {
                    'total_deducted': str(total_deducted),
                    'pending_deposit': str(pending_deposit),
                    'deposited': str(deposited),
                    'filed': str(filed),
                    'threshold_exceeded_vendors': threshold_exceeded,
                },
                'returns': {
                    'draft': returns_draft,
                    'submitted': returns_submitted,
                    'overdue': returns_overdue,
                },
                'reconciliation': {
                    'matched': matched,
                    'mismatched': mismatched,
                    'pending': pending_recon,
                },
                'alerts': {
                    'threshold_exceeded': threshold_exceeded,
                    'returns_overdue': returns_overdue,
                    'pan_missing': pan_missing,
                },
            }
        )


# Add to imports
from rest_framework.views import APIView
