import uuid
from decimal import Decimal

from django.db.models import Avg, Count, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership

from .models import (
    FleetTollTransaction,
    FleetTrip,
    TransportInvoice,
    TripCostCenter,
    TripExpenseLine,
    TripProfitabilitySummary,
    TripRevenueLine,
)


class TripProfitabilityDetail(APIView):
    """GET /api/v1/fleet/trips/<trip_id>/profitability — Get detailed profitability for a trip."""

    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        trip = (
            FleetTrip.objects.select_related('vehicle', 'driver', 'transport_order__customer')
            .filter(id=trip_id, tenant=request.tenant)
            .first()
        )
        if not trip:
            return Response({'error': 'Trip not found'}, status=404)

        # Get or create profitability summary
        summary, created = TripProfitabilitySummary.objects.get_or_create(
            tenant=request.tenant,
            trip=trip,
            defaults={
                'period': TripProfitabilitySummary.Period.TRIP,
                'period_start': trip.starts_at.date() if trip.starts_at else timezone.localdate(),
                'period_end': trip.ends_at.date() if trip.ends_at else timezone.localdate(),
                'vehicle': trip.vehicle,
                'driver': trip.driver,
                'customer': trip.transport_order.customer
                if trip.transport_order and trip.transport_order.customer_id
                else None,
                'origin': trip.origin,
                'destination': trip.destination,
                'lane_key': f'{trip.origin}|{trip.destination}',
            },
        )

        # Calculate if not finalized or forced refresh
        if not summary.is_finalized or request.query_params.get('refresh') == 'true':
            self._calculate_trip_profitability(summary, trip)

        # Get revenue lines
        revenue_lines = TripRevenueLine.objects.filter(trip=trip).values(
            'description', 'amount', 'is_estimated', 'status'
        )

        # Get expense lines grouped by category
        expense_lines = TripExpenseLine.objects.filter(trip=trip).values(
            'category', 'description', 'amount', 'is_refund', 'status', 'incurred_at'
        )

        # Get toll transactions
        toll_transactions = FleetTollTransaction.objects.filter(trip=trip).aggregate(
            total=Coalesce(Sum('amount'), Decimal('0.00'))
        )

        return Response(
            {
                'trip_id': str(trip.id),
                'trip_number': trip.trip_number,
                'vehicle_reg': trip.vehicle.registration_number if trip.vehicle_id else None,
                'driver_name': trip.driver.name if trip.driver_id else None,
                'customer_name': trip.transport_order.customer.name
                if trip.transport_order and trip.transport_order.customer_id
                else None,
                'origin': trip.origin,
                'destination': trip.destination,
                'starts_at': trip.starts_at.isoformat() if trip.starts_at else None,
                'ends_at': trip.ends_at.isoformat() if trip.ends_at else None,
                'distance_km': (trip.route_distance_m / 1000) if trip.route_distance_m else None,
                'summary': {
                    'total_revenue': str(summary.total_revenue),
                    'total_expense': str(summary.total_expense),
                    'gross_margin': str(summary.gross_margin),
                    'margin_percentage': str(summary.margin_percentage),
                    'revenue_per_km': str(summary.revenue_per_km) if summary.revenue_per_km else None,
                    'expense_per_km': str(summary.expense_per_km) if summary.expense_per_km else None,
                    'margin_per_km': str(summary.margin_per_km) if summary.margin_per_km else None,
                    'fuel_efficiency_kmpl': str(summary.fuel_efficiency_kmpl) if summary.fuel_efficiency_kmpl else None,
                },
                'revenue_breakdown': {
                    'freight': str(summary.freight_revenue),
                    'detention': str(summary.detention_revenue),
                    'additional_services': str(summary.additional_service_revenue),
                },
                'expense_breakdown': {
                    'fuel': str(summary.fuel_expense),
                    'toll': str(summary.toll_expense),
                    'loading_unloading': str(summary.loading_unloading_expense),
                    'allowance': str(summary.allowance_expense),
                    'permit': str(summary.permit_expense),
                    'repair_maintenance': str(summary.repair_maintenance_expense),
                    'parking': str(summary.parking_expense),
                    'commission': str(summary.commission_expense),
                    'other': str(summary.other_expense),
                    'driver_salary': str(summary.driver_salary_expense),
                    'detention_cost': str(summary.detention_cost),
                },
                'revenue_lines': list(revenue_lines),
                'expense_lines': list(expense_lines),
                'toll_transactions_total': str(toll_transactions['total']),
                'is_finalized': summary.is_finalized,
                'finalized_at': summary.finalized_at.isoformat() if summary.finalized_at else None,
            }
        )

    def _calculate_trip_profitability(self, summary, trip):
        # Revenue from TransportInvoice
        invoice_revenue = TransportInvoice.objects.filter(trip=trip).aggregate(
            total=Coalesce(Sum('amount'), Decimal('0.00'))
        )['total']

        # Revenue lines
        revenue_lines = TripRevenueLine.objects.filter(trip=trip, status__in=['SUBMITTED', 'APPROVED'])
        freight_revenue = revenue_lines.filter(description__icontains='freight').aggregate(
            total=Coalesce(Sum('amount'), Decimal('0.00'))
        )['total']
        detention_revenue = revenue_lines.filter(description__icontains='detention').aggregate(
            total=Coalesce(Sum('amount'), Decimal('0.00'))
        )['total']
        additional_revenue = (
            revenue_lines.exclude(description__icontains='freight')
            .exclude(description__icontains='detention')
            .aggregate(total=Coalesce(Sum('amount'), Decimal('0.00')))['total']
        )

        # Expense lines
        expense_lines = TripExpenseLine.objects.filter(trip=trip, status__in=['SUBMITTED', 'APPROVED'])
        expense_by_category = expense_lines.values('category').annotate(total=Coalesce(Sum('amount'), Decimal('0.00')))

        category_map = {item['category']: item['total'] for item in expense_by_category}

        # Toll transactions
        toll_total = FleetTollTransaction.objects.filter(trip=trip).aggregate(
            total=Coalesce(Sum('amount'), Decimal('0.00'))
        )['total']

        # Driver salary allocation (simplified - would need proper allocation logic)
        driver_salary = Decimal('0.00')
        if trip.driver_id:
            from .models import DriverSalaryRecord

            salary_records = DriverSalaryRecord.objects.filter(trip=trip, status__in=['APPROVED', 'PAID']).aggregate(
                total=Coalesce(Sum('net_pay'), Decimal('0.00'))
            )['total']
            if salary_records:
                driver_salary = salary_records

        summary.freight_revenue = freight_revenue or Decimal('0.00')
        summary.detention_revenue = detention_revenue or Decimal('0.00')
        summary.additional_service_revenue = additional_revenue or Decimal('0.00')
        summary.total_revenue = (
            (freight_revenue or Decimal('0.00'))
            + (detention_revenue or Decimal('0.00'))
            + (additional_revenue or Decimal('0.00'))
        )

        summary.fuel_expense = category_map.get('FUEL', Decimal('0.00'))
        summary.toll_expense = toll_total or Decimal('0.00')
        summary.loading_unloading_expense = category_map.get('LOADING', Decimal('0.00'))
        summary.allowance_expense = category_map.get('ALLOWANCE', Decimal('0.00'))
        summary.permit_expense = category_map.get('PERMIT', Decimal('0.00'))
        summary.repair_maintenance_expense = category_map.get('REPAIR', Decimal('0.00'))
        summary.parking_expense = category_map.get('PARKING', Decimal('0.00'))
        summary.commission_expense = category_map.get('COMMISSION', Decimal('0.00'))
        summary.other_expense = category_map.get('OTHER', Decimal('0.00'))
        summary.driver_salary_expense = driver_salary
        summary.detention_cost = Decimal('0.00')  # Would be calculated from dock appointments

        summary.total_expense = sum(
            [
                summary.fuel_expense,
                summary.toll_expense,
                summary.loading_unloading_expense,
                summary.allowance_expense,
                summary.permit_expense,
                summary.repair_maintenance_expense,
                summary.parking_expense,
                summary.commission_expense,
                summary.other_expense,
                summary.driver_salary_expense,
                summary.detention_cost,
            ]
        )

        summary.calculate_margin()

        if not summary.is_finalized:
            summary.save(
                update_fields=[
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
                    'updated_at',
                ]
            )


class TripProfitabilityList(APIView):
    """GET /api/v1/fleet/profitability — List trip profitability with filters."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        queryset = TripProfitabilitySummary.objects.select_related('trip', 'vehicle', 'driver', 'customer').filter(
            tenant=request.tenant
        )

        # Filters
        vehicle_id = request.query_params.get('vehicle_id')
        driver_id = request.query_params.get('driver_id')
        customer_id = request.query_params.get('customer_id')
        period = request.query_params.get('period')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        min_margin = request.query_params.get('min_margin')
        max_margin = request.query_params.get('max_margin')
        is_finalized = request.query_params.get('is_finalized')

        if vehicle_id:
            queryset = queryset.filter(vehicle_id=vehicle_id)
        if driver_id:
            queryset = queryset.filter(driver_id=driver_id)
        if customer_id:
            queryset = queryset.filter(customer_id=customer_id)
        if period:
            queryset = queryset.filter(period=period)
        if date_from:
            queryset = queryset.filter(period_start__gte=date_from)
        if date_to:
            queryset = queryset.filter(period_end__lte=date_to)
        if min_margin:
            queryset = queryset.filter(margin_percentage__gte=Decimal(min_margin))
        if max_margin:
            queryset = queryset.filter(margin_percentage__lte=Decimal(max_margin))
        if is_finalized is not None:
            queryset = queryset.filter(is_finalized=is_finalized.lower() == 'true')

        # Ordering
        ordering = request.query_params.get('ordering', '-period_start')
        queryset = queryset.order_by(ordering)

        # Pagination
        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = queryset.count()
        items = queryset[start:end]

        results = []
        for summary in items:
            results.append(
                {
                    'id': str(summary.id),
                    'trip_id': str(summary.trip_id),
                    'trip_number': summary.trip.trip_number,
                    'period': summary.period,
                    'period_start': str(summary.period_start),
                    'period_end': str(summary.period_end),
                    'vehicle_reg': summary.vehicle.registration_number if summary.vehicle_id else None,
                    'driver_name': summary.driver.name if summary.driver_id else None,
                    'customer_name': summary.customer.name if summary.customer_id else None,
                    'origin': summary.origin,
                    'destination': summary.destination,
                    'total_revenue': str(summary.total_revenue),
                    'total_expense': str(summary.total_expense),
                    'gross_margin': str(summary.gross_margin),
                    'margin_percentage': str(summary.margin_percentage),
                    'revenue_per_km': str(summary.revenue_per_km) if summary.revenue_per_km else None,
                    'expense_per_km': str(summary.expense_per_km) if summary.expense_per_km else None,
                    'margin_per_km': str(summary.margin_per_km) if summary.margin_per_km else None,
                    'fuel_efficiency_kmpl': str(summary.fuel_efficiency_kmpl) if summary.fuel_efficiency_kmpl else None,
                    'is_finalized': summary.is_finalized,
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


class TripProfitabilityAggregate(APIView):
    """GET /api/v1/fleet/profitability/aggregate — Aggregate profitability by cost center."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        group_by = request.query_params.get('group_by', 'vehicle')  # vehicle, driver, customer, lane, branch
        period = request.query_params.get('period', 'MONTHLY')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        queryset = TripProfitabilitySummary.objects.filter(tenant=request.tenant)

        if date_from:
            queryset = queryset.filter(period_start__gte=date_from)
        if date_to:
            queryset = queryset.filter(period_end__lte=date_to)
        if period:
            queryset = queryset.filter(period=period)

        # Group by the requested dimension
        if group_by == 'vehicle':
            group_field = 'vehicle__registration_number'
            name_field = 'vehicle__registration_number'
            id_field = 'vehicle_id'
        elif group_by == 'driver':
            group_field = 'driver__name'
            name_field = 'driver__name'
            id_field = 'driver_id'
        elif group_by == 'customer':
            group_field = 'customer__name'
            name_field = 'customer__name'
            id_field = 'customer_id'
        elif group_by == 'lane':
            group_field = 'lane_key'
            name_field = 'lane_key'
            id_field = 'lane_key'
        elif group_by == 'branch':
            group_field = 'trip__branch__name'
            name_field = 'trip__branch__name'
            id_field = 'trip__branch_id'
        else:
            group_field = 'vehicle__registration_number'
            name_field = 'vehicle__registration_number'
            id_field = 'vehicle_id'

        aggregates = (
            queryset.values(group_field)
            .annotate(
                trip_count=Count('id'),
                total_distance_km=Coalesce(Sum('trip__route_distance_m'), Decimal('0')) / 1000,
                total_revenue=Coalesce(Sum('total_revenue'), Decimal('0.00')),
                total_expense=Coalesce(Sum('total_expense'), Decimal('0.00')),
                total_gross_margin=Coalesce(Sum('gross_margin'), Decimal('0.00')),
                avg_margin_percentage=Coalesce(Avg('margin_percentage'), Decimal('0.00')),
                avg_revenue_per_km=Coalesce(Avg('revenue_per_km'), Decimal('0.00')),
                avg_expense_per_km=Coalesce(Avg('expense_per_km'), Decimal('0.00')),
            )
            .order_by('-total_gross_margin')
        )

        results = []
        for agg in aggregates:
            revenue = agg['total_revenue']
            expense = agg['total_expense']
            margin = agg['total_gross_margin']
            margin_pct = (margin / revenue * 100).quantize(Decimal('0.01')) if revenue > 0 else Decimal('0.00')

            results.append(
                {
                    'group_id': str(agg[id_field]) if agg[id_field] else None,
                    'group_name': agg[name_field] or 'Unknown',
                    'trip_count': agg['trip_count'],
                    'total_distance_km': str(agg['total_distance_km']),
                    'total_revenue': str(revenue),
                    'total_expense': str(expense),
                    'gross_margin': str(margin),
                    'margin_percentage': str(margin_pct),
                    'avg_revenue_per_km': str(agg['avg_revenue_per_km']),
                    'avg_expense_per_km': str(agg['avg_expense_per_km']),
                }
            )

        # Also get or create cost center records for the period
        cost_centers = TripCostCenter.objects.filter(
            tenant=request.tenant,
            cost_center_type=group_by.upper(),
            period_start__gte=date_from if date_from else timezone.localdate() - timezone.timedelta(days=365),
            period_end__lte=date_to if date_to else timezone.localdate(),
        ).order_by('-gross_margin')[:20]

        top_centers = []
        for cc in cost_centers:
            top_centers.append(
                {
                    'cost_center_id': str(cc.cost_center_id),
                    'cost_center_name': cc.cost_center_name,
                    'trip_count': cc.trip_count,
                    'total_revenue': str(cc.total_revenue),
                    'total_expense': str(cc.total_expense),
                    'gross_margin': str(cc.gross_margin),
                    'margin_percentage': str(cc.margin_percentage),
                    'top_profitable_trips': cc.top_profitable_trips,
                    'top_loss_trips': cc.top_loss_trips,
                }
            )

        return Response(
            {
                'group_by': group_by,
                'period': period,
                'aggregates': results,
                'top_cost_centers': top_centers,
            }
        )


class TripCostCenterList(APIView):
    """GET /api/v1/fleet/cost-centers — List cost center records."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        cost_center_type = request.query_params.get('type')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        queryset = TripCostCenter.objects.filter(tenant=request.tenant)

        if cost_center_type:
            queryset = queryset.filter(cost_center_type=cost_center_type)
        if date_from:
            queryset = queryset.filter(period_start__gte=date_from)
        if date_to:
            queryset = queryset.filter(period_end__lte=date_to)

        queryset = queryset.order_by('-period_start', '-gross_margin')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = queryset.count()
        items = queryset[start:end]

        results = []
        for cc in items:
            results.append(
                {
                    'id': str(cc.id),
                    'cost_center_type': cc.cost_center_type,
                    'cost_center_id': str(cc.cost_center_id),
                    'cost_center_name': cc.cost_center_name,
                    'cost_center_code': cc.cost_center_code,
                    'period_start': str(cc.period_start),
                    'period_end': str(cc.period_end),
                    'trip_count': cc.trip_count,
                    'total_distance_km': str(cc.total_distance_km),
                    'total_revenue': str(cc.total_revenue),
                    'total_expense': str(cc.total_expense),
                    'gross_margin': str(cc.gross_margin),
                    'margin_percentage': str(cc.margin_percentage),
                    'revenue_breakdown': cc.revenue_breakdown,
                    'expense_breakdown': cc.expense_breakdown,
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


class TripProfitabilityFinalize(APIView):
    """POST /api/v1/fleet/trips/<trip_id>/profitability/finalize — Finalize trip profitability."""

    permission_classes = [HasTenantMembership]

    def post(self, request, trip_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can finalize profitability.')

        summary = get_object_or_404(TripProfitabilitySummary.objects.filter(trip_id=trip_id, tenant=request.tenant))

        if summary.is_finalized:
            return Response({'error': 'Profitability already finalized'}, status=400)

        summary.is_finalized = True
        summary.finalized_at = timezone.now()
        summary.finalized_by = request.user
        summary.save(update_fields=['is_finalized', 'finalized_at', 'finalized_by', 'updated_at'])

        # Update cost center records
        self._update_cost_centers(summary)

        return Response(
            {
                'message': 'Profitability finalized successfully',
                'finalized_at': summary.finalized_at.isoformat(),
            }
        )

    def _update_cost_centers(self, summary):
        """Update cost center records for the trip's period."""
        period_start = summary.period_start
        period_end = summary.period_end

        # Vehicle cost center
        self._upsert_cost_center(
            TripCostCenter.CostCenterType.VEHICLE,
            summary.vehicle_id,
            summary.vehicle.registration_number,
            period_start,
            period_end,
            summary,
        )

        # Driver cost center
        self._upsert_cost_center(
            TripCostCenter.CostCenterType.DRIVER,
            summary.driver_id,
            summary.driver.name,
            period_start,
            period_end,
            summary,
        )

        # Customer cost center
        if summary.customer_id:
            self._upsert_cost_center(
                TripCostCenter.CostCenterType.CUSTOMER,
                summary.customer_id,
                summary.customer.name,
                period_start,
                period_end,
                summary,
            )

        # Lane cost center
        if summary.lane_key:
            self._upsert_cost_center(
                TripCostCenter.CostCenterType.LANE,
                uuid.uuid5(uuid.NAMESPACE_DNS, summary.lane_key),
                summary.lane_key.replace('|', ' → '),
                period_start,
                period_end,
                summary,
            )

    def _upsert_cost_center(
        self, cost_center_type, cost_center_id, cost_center_name, period_start, period_end, summary
    ):

        cc, created = TripCostCenter.objects.update_or_create(
            tenant=summary.tenant,
            cost_center_type=cost_center_type,
            cost_center_id=cost_center_id,
            period_start=period_start,
            period_end=period_end,
            defaults={
                'cost_center_name': cost_center_name,
                'trip_count': 1,
                'total_distance_km': Decimal(str(summary.trip.route_distance_m)) / Decimal('1000')
                if summary.trip.route_distance_m
                else Decimal('0'),
                'total_revenue': summary.total_revenue,
                'total_expense': summary.total_expense,
                'gross_margin': summary.gross_margin,
                'margin_percentage': summary.margin_percentage,
                'revenue_breakdown': {
                    'freight': str(summary.freight_revenue),
                    'detention': str(summary.detention_revenue),
                    'additional_services': str(summary.additional_service_revenue),
                },
                'expense_breakdown': {
                    'fuel': str(summary.fuel_expense),
                    'toll': str(summary.toll_expense),
                    'loading_unloading': str(summary.loading_unloading_expense),
                    'allowance': str(summary.allowance_expense),
                    'permit': str(summary.permit_expense),
                    'repair_maintenance': str(summary.repair_maintenance_expense),
                    'parking': str(summary.parking_expense),
                    'commission': str(summary.commission_expense),
                    'other': str(summary.other_expense),
                    'driver_salary': str(summary.driver_salary_expense),
                    'detention_cost': str(summary.detention_cost),
                },
                'top_profitable_trips': [
                    {
                        'trip_id': str(summary.trip_id),
                        'margin': str(summary.gross_margin),
                        'margin_pct': str(summary.margin_percentage),
                    }
                ]
                if summary.gross_margin > 0
                else [],
                'top_loss_trips': [
                    {
                        'trip_id': str(summary.trip_id),
                        'margin': str(summary.gross_margin),
                        'margin_pct': str(summary.margin_percentage),
                    }
                ]
                if summary.gross_margin < 0
                else [],
            },
        )
