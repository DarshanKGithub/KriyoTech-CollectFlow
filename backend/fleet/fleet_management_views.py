"""
Fleet Management API Views for:
- Tyre Lifecycle & Retreading
- Workshop & Inventory
- Incidents & SOS
- Driver Scorecards
"""

from __future__ import annotations

import csv
import io
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Avg, Count, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.models import AuditLog
from fleet_billing.models import TripExpenseLine

from .models import (
    DriverBonus,
    # Driver Scorecard
    DriverSafetyEvent,
    DriverScoreCard,
    FleetDriver,
    FleetTrip,
    # Core
    FleetVehicle,
    # Incidents
    Incident,
    IncidentAttachment,
    IncidentTimeline,
    PartCategory,
    RoadsideAssistanceVendor,
    SparePart,
    StockAlert,
    StockMovement,
    Tyre,
    # Tyre
    TyreBrand,
    TyreModel,
    TyreRetread,
    TyreRotation,
    TyreRotationSchedule,
    Workshop,
    WorkshopStock,
)
from .serializers import (
    DriverBonusSerializer,
    DriverSafetyEventSerializer,
    DriverScoreCardSerializer,
    IncidentAttachmentSerializer,
    IncidentSerializer,
    PartCategorySerializer,
    RoadsideAssistanceVendorSerializer,
    SparePartSerializer,
    StockAlertSerializer,
    StockMovementSerializer,
    TyreBrandSerializer,
    TyreModelSerializer,
    TyreRetreadSerializer,
    TyreRotationScheduleSerializer,
    TyreRotationSerializer,
    TyreSerializer,
    WorkshopSerializer,
    WorkshopStockSerializer,
)

logger = logging.getLogger('fleet.management')


# =============================================================================
# TYRE LIFECYCLE VIEWS
# =============================================================================


class TyreBrandListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        brands = TyreBrand.objects.filter(tenant=tenant, is_active=True)
        serializer = TyreBrandSerializer(brands, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        serializer = TyreBrandSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(tenant=tenant)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TyreBrandDetail(APIView):
    def get_object(self, tenant, pk):
        try:
            return TyreBrand.objects.get(tenant=tenant, pk=pk)
        except TyreBrand.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Tyre brand not found') from cause

    def get(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        brand = self.get_object(tenant, pk)
        serializer = TyreBrandSerializer(brand)
        return Response(serializer.data)

    def patch(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        brand = self.get_object(tenant, pk)
        serializer = TyreBrandSerializer(brand, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        brand = self.get_object(tenant, pk)
        brand.is_active = False
        brand.save(update_fields=['is_active', 'updated_at'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class TyreModelListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        brand_id = request.GET.get('brand')
        models = TyreModel.objects.filter(tenant=tenant, is_active=True).select_related('brand')
        if brand_id:
            models = models.filter(brand_id=brand_id)
        serializer = TyreModelSerializer(models, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = TyreModelSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TyreModelDetail(APIView):
    def get_object(self, tenant, pk):
        try:
            return TyreModel.objects.select_related('brand').get(tenant=tenant, pk=pk)
        except TyreModel.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Tyre model not found') from cause

    def get(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        model = self.get_object(tenant, pk)
        serializer = TyreModelSerializer(model)
        return Response(serializer.data)

    def patch(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        model = self.get_object(tenant, pk)
        serializer = TyreModelSerializer(model, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        model = self.get_object(tenant, pk)
        model.is_active = False
        model.save(update_fields=['is_active', 'updated_at'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class TyreListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        vehicle_id = request.GET.get('vehicle')
        status_param = request.GET.get('status')
        brand_id = request.GET.get('brand')
        model_id = request.GET.get('model')

        tyres = Tyre.objects.filter(tenant=tenant).select_related('brand', 'model', 'vehicle')
        if vehicle_id:
            tyres = tyres.filter(vehicle_id=vehicle_id)
        if status_param:
            tyres = tyres.filter(status=status_param)
        if brand_id:
            tyres = tyres.filter(brand_id=brand_id)
        if model_id:
            tyres = tyres.filter(model_id=model_id)

        serializer = TyreSerializer(tyres, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = TyreSerializer(data=data)
        if serializer.is_valid():
            tyre = serializer.save()
            tyre.calculate_cost_per_km()
            AuditLog.objects.create(
                tenant=tenant,
                actor=request.user,
                action='TYRE_CREATED',
                object_type='Tyre',
                object_id=str(tyre.id),
                metadata={'serial_number': tyre.serial_number, 'brand': str(tyre.brand_id)},
            )
            return Response(TyreSerializer(tyre).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TyreDetail(APIView):
    def get_object(self, tenant, pk):
        try:
            return Tyre.objects.select_related('brand', 'model', 'vehicle').get(tenant=tenant, pk=pk)
        except Tyre.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Tyre not found') from cause

    def get(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        tyre = self.get_object(tenant, pk)
        serializer = TyreSerializer(tyre)
        return Response(serializer.data)

    def patch(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        tyre = self.get_object(tenant, pk)
        serializer = TyreSerializer(tyre, data=request.data, partial=True)
        if serializer.is_valid():
            tyre = serializer.save()
            tyre.calculate_cost_per_km()
            return Response(TyreSerializer(tyre).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        tyre = self.get_object(tenant, pk)
        tyre.status = 'SCRAPPED'
        tyre.scrapped_at = timezone.now()
        tyre.scrap_reason = request.data.get('reason', 'Deleted via API')
        tyre.save(update_fields=['status', 'scrapped_at', 'scrap_reason', 'updated_at'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class TyreAssignVehicle(APIView):
    """Assign/unassign tyre to vehicle."""

    def post(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        try:
            tyre = Tyre.objects.get(tenant=tenant, pk=pk)
        except Tyre.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Tyre not found') from cause

        vehicle_id = request.data.get('vehicle_id')
        position = request.data.get('position', '')
        axle_number = request.data.get('axle_number')

        if vehicle_id:
            try:
                vehicle = FleetVehicle.objects.get(tenant=tenant, pk=vehicle_id)
                tyre.vehicle = vehicle
                tyre.status = 'IN_USE'
            except FleetVehicle.DoesNotExist:
                return Response({'error': 'Vehicle not found'}, status=status.HTTP_404_NOT_FOUND)
        else:
            tyre.vehicle = None
            tyre.status = 'SPARE'
            tyre.position = ''
            tyre.axle_number = None

        if position:
            tyre.position = position
        if axle_number:
            tyre.axle_number = axle_number

        tyre.save(update_fields=['vehicle', 'status', 'position', 'axle_number', 'updated_at'])

        AuditLog.objects.create(
            tenant=tenant,
            actor=request.user,
            action='TYRE_ASSIGNED',
            object_type='Tyre',
            object_id=str(tyre.id),
            metadata={'vehicle': str(vehicle_id) if vehicle_id else None, 'position': position},
        )

        return Response(TyreSerializer(tyre).data)


class TyreRotationListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        vehicle_id = request.GET.get('vehicle')
        tyre_id = request.GET.get('tyre')

        rotations = TyreRotation.objects.filter(tenant=tenant).select_related('vehicle', 'trip', 'performed_by')
        if vehicle_id:
            rotations = rotations.filter(vehicle_id=vehicle_id)
        if tyre_id:
            rotations = rotations.filter(rotation_pattern__has_key=tyre_id)

        serializer = TyreRotationSerializer(rotations, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = TyreRotationSerializer(data=data)
        if serializer.is_valid():
            rotation = serializer.save(performed_by=request.user)

            # Update tyre positions
            pattern = rotation.rotation_pattern
            for old_pos, new_pos in pattern.items():
                Tyre.objects.filter(tenant=tenant, pk=old_pos).update(position=new_pos, updated_at=timezone.now())

            AuditLog.objects.create(
                tenant=tenant,
                actor=request.user,
                action='TYRE_ROTATION_RECORDED',
                object_type='TyreRotation',
                object_id=str(rotation.id),
                metadata={'vehicle': str(rotation.vehicle_id), 'pattern': pattern},
            )
            return Response(TyreRotationSerializer(rotation).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TyreRetreadListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        tyre_id = request.GET.get('tyre')

        retreads = TyreRetread.objects.filter(tenant=tenant).select_related('tyre', 'tyre__brand', 'tyre__model')
        if tyre_id:
            retreads = retreads.filter(tyre_id=tyre_id)

        serializer = TyreRetreadSerializer(retreads, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = TyreRetreadSerializer(data=data)
        if serializer.is_valid():
            retread = serializer.save(created_by=request.user)

            # Update tyre
            tyre = retread.tyre
            tyre.retread_count = retread.retread_number
            tyre.last_retread_date = retread.retread_date
            tyre.last_retread_tread_depth_mm = retread.tread_depth_after_mm
            tyre.current_tread_depth_mm = retread.tread_depth_after_mm
            tyre.total_retread_cost += retread.retread_cost
            tyre.status = 'RETREADED'
            tyre.total_km_run = Decimal('0.00')  # Reset km after retread
            tyre.save(
                update_fields=[
                    'retread_count',
                    'last_retread_date',
                    'last_retread_tread_depth_mm',
                    'current_tread_depth_mm',
                    'total_retread_cost',
                    'status',
                    'total_km_run',
                    'updated_at',
                ]
            )
            tyre.calculate_cost_per_km()

            AuditLog.objects.create(
                tenant=tenant,
                actor=request.user,
                action='TYRE_RETREADED',
                object_type='TyreRetread',
                object_id=str(retread.id),
                metadata={
                    'tyre': str(retread.tyre_id),
                    'retread_number': retread.retread_number,
                    'cost': str(retread.retread_cost),
                },
            )
            return Response(TyreRetreadSerializer(retread).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TyreRotationScheduleListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        schedules = TyreRotationSchedule.objects.filter(tenant=tenant, is_active=True)
        serializer = TyreRotationScheduleSerializer(schedules, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = TyreRotationScheduleSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TyreAnalyticsView(APIView):
    """Get tyre analytics and cost per km by brand/model."""

    def get(self, request):
        tenant = getattr(request, 'tenant', None)

        # Cost per km by brand
        brand_costs = (
            Tyre.objects.filter(tenant=tenant, total_km_run__gt=0)
            .values('brand__name')
            .annotate(
                avg_cost_per_km=Avg('cost_per_km'),
                total_tyres=Count('id'),
                total_km=Sum('total_km_run'),
                total_cost=Sum('purchase_cost') + Sum('total_retread_cost'),
            )
            .order_by('avg_cost_per_km')
        )

        # Cost per km by model
        model_costs = (
            Tyre.objects.filter(tenant=tenant, total_km_run__gt=0)
            .values('model__name', 'model__size', 'brand__name')
            .annotate(
                avg_cost_per_km=Avg('cost_per_km'),
                total_tyres=Count('id'),
                total_km=Sum('total_km_run'),
            )
            .order_by('avg_cost_per_km')
        )

        # Retread statistics
        retread_stats = TyreRetread.objects.filter(tenant=tenant).aggregate(
            total_retreads=Count('id'),
            total_cost=Sum('retread_cost'),
            avg_cost=Avg('retread_cost'),
        )

        # Tyres due for rotation
        rotation_due = []
        schedules = TyreRotationSchedule.objects.filter(tenant=tenant, is_active=True)
        for schedule in schedules:
            vehicles = FleetVehicle.objects.filter(tenant=tenant)  # Filter by vehicle type in production
            for vehicle in vehicles:
                last_rotation = (
                    TyreRotation.objects.filter(tenant=tenant, vehicle=vehicle).order_by('-rotation_date').first()
                )
                if last_rotation:
                    km_since = (
                        vehicle.current_odometer_km - last_rotation.odometer_km if vehicle.current_odometer_km else 0
                    )
                    if km_since >= schedule.rotation_interval_km:
                        rotation_due.append(
                            {
                                'vehicle': str(vehicle.id),
                                'vehicle_reg': vehicle.registration_number,
                                'km_since_rotation': float(km_since),
                                'interval_km': schedule.rotation_interval_km,
                            }
                        )

        # Tyres needing attention (low tread, damaged, etc.)
        low_tread_tyres = Tyre.objects.filter(
            tenant=tenant,
            status='IN_USE',
            current_tread_depth_mm__lt=4.0,  # Less than 4mm
        ).select_related('vehicle', 'brand', 'model')[:20]

        return Response(
            {
                'brand_costs': list(brand_costs),
                'model_costs': list(model_costs),
                'retread_stats': retread_stats,
                'rotation_due': rotation_due,
                'low_tread_tyres': TyreSerializer(low_tread_tyres, many=True).data,
            }
        )


# =============================================================================
# WORKSHOP & INVENTORY VIEWS
# =============================================================================


class PartCategoryListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        categories = PartCategory.objects.filter(tenant=tenant, is_active=True)
        serializer = PartCategorySerializer(categories, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = PartCategorySerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SparePartListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        category_id = request.GET.get('category')
        critical_only = request.GET.get('critical_only') == 'true'
        low_stock_only = request.GET.get('low_stock_only') == 'true'

        parts = SparePart.objects.filter(tenant=tenant, is_active=True).select_related('category')
        if category_id:
            parts = parts.filter(category_id=category_id)
        if critical_only:
            parts = parts.filter(is_critical=True)
        if low_stock_only:
            # This would need annotation with stock levels - simplified for now
            pass

        serializer = SparePartSerializer(parts, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = SparePartSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SparePartDetail(APIView):
    def get_object(self, tenant, pk):
        try:
            return SparePart.objects.select_related('category').get(tenant=tenant, pk=pk)
        except SparePart.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Spare part not found') from cause

    def get(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        part = self.get_object(tenant, pk)
        serializer = SparePartSerializer(part)
        return Response(serializer.data)

    def patch(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        part = self.get_object(tenant, pk)
        serializer = SparePartSerializer(part, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        part = self.get_object(tenant, pk)
        part.is_active = False
        part.save(update_fields=['is_active', 'updated_at'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkshopListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        workshops = Workshop.objects.filter(tenant=tenant, is_active=True)
        serializer = WorkshopSerializer(workshops, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = WorkshopSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class WorkshopStockView(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        workshop_id = request.GET.get('workshop')
        part_id = request.GET.get('part')
        low_stock = request.GET.get('low_stock') == 'true'
        critical = request.GET.get('critical') == 'true'

        stocks = WorkshopStock.objects.filter(tenant=tenant).select_related('workshop', 'part', 'part__category')

        if workshop_id:
            stocks = stocks.filter(workshop_id=workshop_id)
        if part_id:
            stocks = stocks.filter(part_id=part_id)
        if low_stock:
            stocks = stocks.filter(quantity_on_hand__lte=models.F('part__reorder_level'))
        if critical:
            stocks = stocks.filter(part__is_critical=True)

        serializer = WorkshopStockSerializer(stocks, many=True)
        return Response(serializer.data)


class StockMovementListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        workshop_id = request.GET.get('workshop')
        part_id = request.GET.get('part')
        movement_type = request.GET.get('type')
        days = int(request.GET.get('days', 30))

        start_date = timezone.now() - timedelta(days=days)
        movements = StockMovement.objects.filter(tenant=tenant, created_at__gte=start_date).select_related(
            'workshop', 'part', 'performed_by'
        )

        if workshop_id:
            movements = movements.filter(workshop_id=workshop_id)
        if part_id:
            movements = movements.filter(part_id=part_id)
        if movement_type:
            movements = movements.filter(movement_type=movement_type)

        serializer = StockMovementSerializer(movements, many=True)
        return Response(serializer.data)

    @transaction.atomic
    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = StockMovementSerializer(data=data)
        if serializer.is_valid():
            movement = serializer.save(performed_by=request.user)

            # Update workshop stock
            stock, _ = WorkshopStock.objects.get_or_create(
                tenant=tenant,
                workshop=movement.workshop,
                part=movement.part,
                defaults={'quantity_on_hand': Decimal('0.00')},
            )

            if movement.movement_type in ['RECEIPT', 'RETURN', 'ADJUSTMENT_IN', 'TRANSFER_IN']:
                stock.quantity_on_hand += movement.quantity
            elif movement.movement_type in ['ISSUE', 'ADJUSTMENT_OUT', 'TRANSFER_OUT']:
                stock.quantity_on_hand -= movement.quantity
            elif movement.movement_type == 'PHYSICAL_COUNT':
                stock.quantity_on_hand = movement.quantity

            stock.save(update_fields=['quantity_on_hand', 'updated_at'])

            # Check for low stock alerts
            if stock.is_below_reorder or stock.is_below_min:
                alert_type = (
                    'OUT_OF_STOCK'
                    if stock.available_quantity <= 0
                    else ('BELOW_MIN' if stock.is_below_min else 'BELOW_REORDER')
                )
                StockAlert.objects.get_or_create(
                    tenant=tenant,
                    workshop=stock.workshop,
                    part=stock.part,
                    alert_type=alert_type,
                    status='OPEN',
                    defaults={
                        'current_quantity': stock.available_quantity,
                        'threshold_quantity': stock.part.reorder_level
                        if alert_type == 'BELOW_REORDER'
                        else stock.part.min_stock_level,
                        'message': f'Part {stock.part.name} is {alert_type.lower().replace("_", " ")} at {stock.workshop.name}. Current: {stock.available_quantity}',
                    },
                )

            return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class StockAlertListView(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        workshop_id = request.GET.get('workshop')
        status_filter = request.GET.get('status')

        alerts = StockAlert.objects.filter(tenant=tenant).select_related('workshop', 'part', 'acknowledged_by')
        if workshop_id:
            alerts = alerts.filter(workshop_id=workshop_id)
        if status_filter:
            alerts = alerts.filter(status=status_filter)

        serializer = StockAlertSerializer(alerts, many=True)
        return Response(serializer.data)

    def post(self, request, pk):
        """Acknowledge or resolve alert."""
        tenant = getattr(request, 'tenant', None)
        try:
            alert = StockAlert.objects.get(tenant=tenant, pk=pk)
        except StockAlert.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Alert not found') from cause

        action = request.data.get('action')
        if action == 'acknowledge':
            alert.status = 'ACKNOWLEDGED'
            alert.acknowledged_by = request.user
            alert.acknowledged_at = timezone.now()
            alert.save(update_fields=['status', 'acknowledged_by', 'acknowledged_at', 'updated_at'])
        elif action == 'resolve':
            alert.status = 'RESOLVED'
            alert.resolved_at = timezone.now()
            alert.save(update_fields=['status', 'resolved_at', 'updated_at'])

        return Response(StockAlertSerializer(alert).data)


class InventoryExportView(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        workshop_id = request.GET.get('workshop')

        stocks = WorkshopStock.objects.filter(tenant=tenant).select_related('workshop', 'part', 'part__category')
        if workshop_id:
            stocks = stocks.filter(workshop_id=workshop_id)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            [
                'Workshop',
                'Part Number',
                'Part Name',
                'Category',
                'UOM',
                'On Hand',
                'Reserved',
                'Available',
                'Min Level',
                'Reorder Level',
                'On Order',
                'Standard Cost',
                'Total Value',
                'Below Min',
                'Below Reorder',
            ]
        )

        for stock in stocks.select_related('workshop', 'part', 'part__category'):
            writer.writerow(
                [
                    stock.workshop.name,
                    stock.part.part_number,
                    stock.part.name,
                    stock.part.category.name if stock.part.category else '',
                    stock.part.uom,
                    float(stock.quantity_on_hand),
                    float(stock.quantity_reserved),
                    float(stock.available_quantity),
                    float(stock.part.min_stock_level),
                    float(stock.part.reorder_level),
                    float(stock.quantity_on_order),
                    float(stock.part.standard_cost),
                    float(stock.available_quantity * stock.part.standard_cost),
                    'Yes' if stock.is_below_min else 'No',
                    'Yes' if stock.is_below_reorder else 'No',
                ]
            )

        response = Response(output.getvalue(), content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="inventory_{date.today()}.csv"'
        return response


# =============================================================================
# INCIDENT & SOS VIEWS
# =============================================================================


class IncidentListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        vehicle_id = request.GET.get('vehicle')
        driver_id = request.GET.get('driver')
        status_filter = request.GET.get('status')
        severity = request.GET.get('severity')
        incident_type = request.GET.get('type')
        days = int(request.GET.get('days', 30))

        start_date = timezone.now() - timedelta(days=days)
        incidents = Incident.objects.filter(tenant=tenant, occurred_at__gte=start_date).select_related(
            'vehicle', 'driver', 'trip', 'assigned_mechanic_vendor', 'reported_by'
        )

        if vehicle_id:
            incidents = incidents.filter(vehicle_id=vehicle_id)
        if driver_id:
            incidents = incidents.filter(driver_id=driver_id)
        if status_filter:
            incidents = incidents.filter(status=status_filter)
        if severity:
            incidents = incidents.filter(severity=severity)
        if incident_type:
            incidents = incidents.filter(incident_type=incident_type)

        serializer = IncidentSerializer(incidents, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = IncidentSerializer(data=data)
        if serializer.is_valid():
            incident = serializer.save(reported_by=request.user)

            # Auto-assign nearest roadside vendor for breakdowns
            if incident.incident_type in ['BREAKDOWN', 'FLAT_TYRE', 'MECHANICAL', 'ELECTRICAL']:
                self._assign_nearest_vendor(incident)

            # Create timeline entry
            IncidentTimeline.objects.create(
                tenant=tenant,
                incident=incident,
                event_type='REPORTED',
                description=f'Incident reported: {incident.get_incident_type_display()}',
                created_by=request.user,
            )

            AuditLog.objects.create(
                tenant=tenant,
                actor=request.user,
                action='INCIDENT_CREATED',
                object_type='Incident',
                object_id=str(incident.id),
                metadata={
                    'type': incident.incident_type,
                    'vehicle': str(incident.vehicle_id),
                    'severity': incident.severity,
                },
            )
            return Response(IncidentSerializer(incident).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def _assign_nearest_vendor(self, incident):
        """Auto-assign nearest roadside assistance vendor."""
        vendors = RoadsideAssistanceVendor.objects.filter(tenant=incident.tenant, is_active=True).select_related(
            'vendor'
        )

        # In production, calculate distance from incident location
        # For now, assign first available vendor with matching services
        for rv in vendors:
            services = rv.services_offered or []
            incident_type = incident.incident_type
            if (
                incident_type == 'FLAT_TYRE'
                and 'tyre' in services
                or incident_type in ['BREAKDOWN', 'MECHANICAL']
                and 'mechanic' in services
                or incident_type == 'FUEL_EMPTY'
                and 'fuel' in services
            ):
                incident.assigned_mechanic_vendor = rv.vendor
                incident.assigned_at = timezone.now()
                incident.status = 'ASSIGNED'
                incident.save(update_fields=['assigned_mechanic_vendor', 'assigned_at', 'status', 'updated_at'])
                break


class IncidentDetail(APIView):
    def get_object(self, tenant, pk):
        try:
            return Incident.objects.select_related(
                'vehicle', 'driver', 'trip', 'assigned_mechanic_vendor', 'reported_by', 'resolved_by'
            ).get(tenant=tenant, pk=pk)
        except Incident.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Incident not found') from cause

    def get(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        incident = self.get_object(tenant, pk)
        serializer = IncidentSerializer(incident)
        return Response(serializer.data)

    def patch(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        incident = self.get_object(tenant, pk)
        old_status = incident.status

        serializer = IncidentSerializer(incident, data=request.data, partial=True)
        if serializer.is_valid():
            incident = serializer.save()

            # Create timeline entry for status change
            if 'status' in request.data and request.data['status'] != old_status:
                IncidentTimeline.objects.create(
                    tenant=tenant,
                    incident=incident,
                    event_type='STATUS_CHANGE',
                    description=f'Status changed from {old_status} to {incident.status}',
                    created_by=request.user,
                )

                if incident.status == 'RESOLVED':
                    incident.resolved_at = timezone.now()
                    incident.resolved_by = request.user
                    if incident.occurred_at:
                        incident.downtime_hours = Decimal(
                            str((incident.resolved_at - incident.occurred_at).total_seconds() / 3600)
                        )
                    incident.save(update_fields=['resolved_at', 'resolved_by', 'downtime_hours', 'updated_at'])

            return Response(IncidentSerializer(incident).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class IncidentAttachmentUpload(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        try:
            incident = Incident.objects.get(tenant=tenant, pk=pk)
        except Incident.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Incident not found') from cause

        files = request.FILES.getlist('files')
        attachments = []
        for file in files:
            attachment = IncidentAttachment.objects.create(
                tenant=tenant,
                incident=incident,
                file=file,
                file_type=file.content_type.split('/')[0] if file.content_type else 'unknown',
                description=request.data.get('description', ''),
                uploaded_by=request.user,
            )
            attachments.append(attachment)

        return Response(IncidentAttachmentSerializer(attachments, many=True).data, status=status.HTTP_201_CREATED)


class IncidentTimelineView(APIView):
    def get(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        try:
            incident = Incident.objects.get(tenant=tenant, pk=pk)
        except Incident.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Incident not found') from cause

        timeline = IncidentTimeline.objects.filter(incident=incident).select_related('created_by')
        serializer = IncidentAttachmentSerializer(timeline, many=True)  # Reuse or create separate
        return Response(
            timeline.values(
                'id', 'event_type', 'description', 'latitude', 'longitude', 'created_by__name', 'created_at'
            )
        )


class RoadsideAssistanceVendorListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        vendors = RoadsideAssistanceVendor.objects.filter(tenant=tenant, is_active=True).select_related('vendor')
        serializer = RoadsideAssistanceVendorSerializer(vendors, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = RoadsideAssistanceVendorSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class NearbyRoadsideVendorsView(APIView):
    """Find nearby roadside vendors for an incident location."""

    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        lat = request.GET.get('lat')
        lng = request.GET.get('lng')
        incident_type = request.GET.get('type')

        if not lat or not lng:
            return Response({'error': 'lat and lng required'}, status=status.HTTP_400_BAD_REQUEST)

        vendors = RoadsideAssistanceVendor.objects.filter(tenant=tenant, is_active=True).select_related('vendor')

        # Filter by service type
        if incident_type:
            type_service_map = {
                'FLAT_TYRE': 'tyre',
                'BREAKDOWN': 'mechanic',
                'MECHANICAL': 'mechanic',
                'ELECTRICAL': 'mechanic',
                'FUEL_EMPTY': 'fuel',
            }
            service = type_service_map.get(incident_type)
            if service:
                vendors = vendors.filter(services_offered__contains=[service])

        # In production, calculate distance and sort
        results = []
        for rv in vendors[:10]:
            results.append(
                {
                    'id': str(rv.id),
                    'vendor_name': rv.vendor.name,
                    'contact': rv.vendor.phone,
                    'services': rv.services_offered,
                    'radius_km': rv.service_radius_km,
                    'response_sla_min': rv.response_time_sla_minutes,
                    'available_24x7': rv.available_24x7,
                }
            )

        return Response({'vendors': results})


# =============================================================================
# DRIVER SCORECARD VIEWS
# =============================================================================


class DriverSafetyEventListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        driver_id = request.GET.get('driver')
        vehicle_id = request.GET.get('vehicle')
        event_type = request.GET.get('type')
        days = int(request.GET.get('days', 30))

        start_date = timezone.now() - timedelta(days=days)
        events = DriverSafetyEvent.objects.filter(tenant=tenant, occurred_at__gte=start_date).select_related(
            'driver', 'vehicle', 'trip'
        )

        if driver_id:
            events = events.filter(driver_id=driver_id)
        if vehicle_id:
            events = events.filter(vehicle_id=vehicle_id)
        if event_type:
            events = events.filter(event_type=event_type)

        serializer = DriverSafetyEventSerializer(events, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = DriverSafetyEventSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DriverScoreCardListView(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        driver_id = request.GET.get('driver')
        period = request.GET.get('period', 'MONTHLY')
        rating = request.GET.get('rating')

        scorecards = DriverScoreCard.objects.filter(tenant=tenant, period=period).select_related('driver')

        if driver_id:
            scorecards = scorecards.filter(driver_id=driver_id)
        if rating:
            scorecards = scorecards.filter(rating=rating)

        serializer = DriverScoreCardSerializer(scorecards, many=True)
        return Response(serializer.data)


class DriverScoreCardCalculateView(APIView):
    """Calculate scorecard for a driver for a period."""

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        driver_id = request.data.get('driver_id')
        period = request.data.get('period', 'MONTHLY')
        period_start = request.data.get('period_start')
        period_end = request.data.get('period_end')

        if not driver_id:
            return Response({'error': 'driver_id required'}, status=status.HTTP_400_BAD_REQUEST)

        if not period_start:
            period_start = (date.today().replace(day=1) - timedelta(days=1)).replace(day=1)
        else:
            period_start = datetime.strptime(period_start, '%Y-%m-%d').date()

        if not period_end:
            if period_start.month == 12:
                period_end = date(period_start.year + 1, 1, 1) - timedelta(days=1)
            else:
                period_end = date(period_start.year, period_start.month + 1, 1) - timedelta(days=1)
        else:
            period_end = datetime.strptime(period_end, '%Y-%m-%d').date()

        try:
            driver = FleetDriver.objects.get(tenant=tenant, pk=driver_id)
        except FleetDriver.DoesNotExist:
            return Response({'error': 'Driver not found'}, status=status.HTTP_404_NOT_FOUND)

        # Get safety events
        safety_events = DriverSafetyEvent.objects.filter(
            tenant=tenant,
            driver=driver,
            occurred_at__date__gte=period_start,
            occurred_at__date__lte=period_end,
        )

        # Get trips
        trips = FleetTrip.objects.filter(
            tenant=tenant,
            driver=driver,
            starts_at__date__gte=period_start,
            starts_at__date__lte=period_end,
        )

        # Calculate metrics
        total_trips = trips.count()
        total_km = trips.aggregate(Sum('distance_km'))['distance_km__sum'] or Decimal('0')
        total_hours = trips.aggregate(Sum('duration_hours'))['duration_hours__sum'] or Decimal('0')

        harsh_braking = safety_events.filter(event_type='HARSH_BRAKING').count()
        harsh_acceleration = safety_events.filter(event_type='HARSH_ACCELERATION').count()
        over_speeding = safety_events.filter(event_type='OVER_SPEEDING').count()
        sharp_turn = safety_events.filter(event_type='SHARP_TURN').count()
        total_safety_events = safety_events.count()

        # Safety score (100 - penalties)
        safety_score = Decimal('100.00')
        safety_score -= Decimal(str(harsh_braking * 2))
        safety_score -= Decimal(str(harsh_acceleration * 2))
        safety_score -= Decimal(str(over_speeding * 5))
        safety_score -= Decimal(str(sharp_turn * 1))
        safety_score -= Decimal(
            str((total_safety_events - harsh_braking - harsh_acceleration - over_speeding - sharp_turn) * 1)
        )
        safety_score = max(safety_score, Decimal('0.00'))

        # On-time delivery
        on_time_trips = trips.filter(status='COMPLETED').count()  # Simplified
        on_time_rate = Decimal('100.00') if total_trips > 0 else Decimal('0.00')

        # Fuel efficiency
        fuel_expenses = TripExpenseLine.objects.filter(
            tenant=tenant,
            trip__in=trips,
            category='FUEL',
        ).aggregate(Sum('amount'), Sum('quantity_litres'))
        fuel_kmpl = Decimal('0.00')
        if fuel_expenses['quantity_litres__sum'] and fuel_expenses['quantity_litres__sum'] > 0:
            fuel_kmpl = (total_km / fuel_expenses['quantity_litres__sum']).quantize(Decimal('0.01'))

        # Overall score (weighted)
        overall_score = (
            safety_score * Decimal('0.4')
            + on_time_rate * Decimal('0.3')
            + min(fuel_kmpl / Decimal('4.0') * Decimal('100'), Decimal('100')) * Decimal('0.3')
        ).quantize(Decimal('0.01'))

        # Rating
        if overall_score >= 90:
            rating = 'EXCELLENT'
        elif overall_score >= 75:
            rating = 'GOOD'
        elif overall_score >= 60:
            rating = 'AVERAGE'
        elif overall_score >= 40:
            rating = 'BELOW_AVERAGE'
        else:
            rating = 'POOR'

        # Bonus eligibility
        bonus_eligible = overall_score >= 85 and safety_score >= 80 and on_time_rate >= 90
        bonus_amount = Decimal('5000.00') if bonus_eligible else Decimal('0.00')

        # Save scorecard
        scorecard, created = DriverScoreCard.objects.update_or_create(
            tenant=tenant,
            driver=driver,
            period=period,
            period_start=period_start,
            defaults={
                'period_end': period_end,
                'total_trips': total_trips,
                'total_km': total_km,
                'total_hours': total_hours,
                'harsh_braking_count': harsh_braking,
                'harsh_acceleration_count': harsh_acceleration,
                'over_speeding_count': over_speeding,
                'sharp_turn_count': sharp_turn,
                'total_safety_events': total_safety_events,
                'safety_score': safety_score,
                'on_time_delivery_rate': on_time_rate,
                'fuel_efficiency_kmpl': fuel_kmpl,
                'overall_score': overall_score,
                'rating': rating,
                'bonus_eligible': bonus_eligible,
                'bonus_amount': bonus_amount,
                'calculated_by': request.user,
            },
        )

        return Response(
            {
                'scorecard': DriverScoreCardSerializer(scorecard).data,
                'created': created,
            }
        )


class DriverBonusListCreate(APIView):
    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        driver_id = request.GET.get('driver')
        status_filter = request.GET.get('status')

        bonuses = DriverBonus.objects.filter(tenant=tenant).select_related('driver', 'scorecard')
        if driver_id:
            bonuses = bonuses.filter(driver_id=driver_id)
        if status_filter:
            bonuses = bonuses.filter(status=status_filter)

        serializer = DriverBonusSerializer(bonuses, many=True)
        return Response(serializer.data)

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = DriverBonusSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DriverBonusApproveView(APIView):
    def post(self, request, pk):
        tenant = getattr(request, 'tenant', None)
        try:
            bonus = DriverBonus.objects.get(tenant=tenant, pk=pk)
        except DriverBonus.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Bonus not found') from cause

        action = request.data.get('action')
        if action == 'approve':
            bonus.status = 'APPROVED'
            bonus.approved_by = request.user
            bonus.approved_at = timezone.now()
        elif action == 'reject':
            bonus.status = 'REJECTED'
        elif action == 'pay':
            bonus.status = 'PAID'
            bonus.paid_at = timezone.now()
            bonus.payment_reference = request.data.get('reference', '')
        else:
            return Response({'error': 'Invalid action'}, status=status.HTTP_400_BAD_REQUEST)

        bonus.save(update_fields=['status', 'approved_by', 'approved_at', 'paid_at', 'payment_reference', 'updated_at'])
        return Response(DriverBonusSerializer(bonus).data)


class DriverAnalyticsView(APIView):
    """Get driver analytics and rankings."""

    def get(self, request):
        tenant = getattr(request, 'tenant', None)
        period = request.GET.get('period', 'MONTHLY')

        # Top drivers by overall score
        top_drivers = (
            DriverScoreCard.objects.filter(tenant=tenant, period=period)
            .select_related('driver')
            .order_by('-overall_score')[:20]
        )

        # Bottom drivers needing attention
        bottom_drivers = (
            DriverScoreCard.objects.filter(tenant=tenant, period=period)
            .select_related('driver')
            .order_by('overall_score')[:10]
        )

        # Safety leaders
        safety_leaders = (
            DriverScoreCard.objects.filter(tenant=tenant, period=period)
            .select_related('driver')
            .order_by('-safety_score')[:10]
        )

        # Fuel efficiency leaders
        fuel_leaders = (
            DriverScoreCard.objects.filter(tenant=tenant, period=period)
            .select_related('driver')
            .order_by('-fuel_efficiency_kmpl')[:10]
        )

        return Response(
            {
                'top_drivers': DriverScoreCardSerializer(top_drivers, many=True).data,
                'bottom_drivers': DriverScoreCardSerializer(bottom_drivers, many=True).data,
                'safety_leaders': DriverScoreCardSerializer(safety_leaders, many=True).data,
                'fuel_leaders': DriverScoreCardSerializer(fuel_leaders, many=True).data,
            }
        )


# Add missing imports at top
from django.db import models
