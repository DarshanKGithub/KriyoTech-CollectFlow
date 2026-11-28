"""
Partner Management Admin Views
"""
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from partners.models import Partner
from .serializers import PartnerSerializer, PartnerCreateSerializer, PartnerProvisionSerializer
from .permissions import IsAdminStaff, IsSuperAdmin
from .models import AdminAuditLog


class PartnerListCreateView(APIView):
    """
    Admin API for listing and creating partners.
    """
    permission_classes = [IsAdminStaff, IsSuperAdmin]

    def get(self, request):
        partners = Partner.objects.all().order_by("-created_at")
        serializer = PartnerSerializer(partners, many=True)
        return Response(serializer.data)

    @transaction.atomic
    def post(self, request):
        serializer = PartnerCreateSerializer(data=request.data)
        if serializer.is_valid():
            partner = serializer.save()
            
            # Audit log
            AdminAuditLog.objects.create(
                actor=request.user,
                actor_role=request.admin_staff.role,
                action="PARTNER_CREATED",
                object_type="Partner",
                object_id=str(partner.id),
                metadata={"name": partner.name, "slug": partner.slug, "product_name": partner.product_name}
            )
            return Response(PartnerSerializer(partner).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PartnerDetailView(APIView):
    """
    Admin API for retrieving, updating, and deleting a partner.
    """
    permission_classes = [IsAdminStaff, IsSuperAdmin]

    def get(self, request, partner_id):
        try:
            partner = Partner.objects.get(id=partner_id)
        except Partner.DoesNotExist:
            return Response({"error": "Partner not found"}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = PartnerSerializer(partner)
        return Response(serializer.data)

    @transaction.atomic
    def patch(self, request, partner_id):
        try:
            partner = Partner.objects.get(id=partner_id)
        except Partner.DoesNotExist:
            return Response({"error": "Partner not found"}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = PartnerSerializer(partner, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            
            # Audit log
            AdminAuditLog.objects.create(
                actor=request.user,
                actor_role=request.admin_staff.role,
                action="PARTNER_UPDATED",
                object_type="Partner",
                object_id=str(partner.id),
                metadata={"updated_fields": list(serializer.validated_data.keys())}
            )
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @transaction.atomic
    def delete(self, request, partner_id):
        try:
            partner = Partner.objects.get(id=partner_id)
        except Partner.DoesNotExist:
            return Response({"error": "Partner not found"}, status=status.HTTP_404_NOT_FOUND)
        
        # Check if partner has active tenants
        from tenants.models import Tenant
        if Tenant.objects.filter(partner=partner, is_deleted=False).exists():
            return Response({"error": "Cannot delete partner with active tenants"}, status=status.HTTP_409_CONFLICT)
        
        partner_name = partner.name
        partner_id_str = str(partner.id)
        partner.delete()
        
        # Audit log
        AdminAuditLog.objects.create(
            actor=request.user,
            actor_role=request.admin_staff.role,
            action="PARTNER_DELETED",
            object_type="Partner",
            object_id=partner_id_str,
            metadata={"name": partner_name}
        )
        return Response({"detail": "Partner deleted successfully"})


class PartnerProvisionView(APIView):
    """
    Admin API for provisioning a partner's workspace.
    """
    permission_classes = [IsAdminStaff, IsSuperAdmin]

    @transaction.atomic
    def post(self, request, partner_id):
        try:
            partner = Partner.objects.get(id=partner_id)
        except Partner.DoesNotExist:
            return Response({"error": "Partner not found"}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = PartnerProvisionSerializer(partner, data=request.data)
        if serializer.is_valid():
            # Update partner with provisioning details
            partner.domain = serializer.validated_data.get("domain", partner.domain)
            partner.status = Partner.Status.ACTIVE
            partner.provisioned_at = timezone.now()
            partner.save(update_fields=["domain", "status", "provisioned_at"])
            
            # Audit log
            AdminAuditLog.objects.create(
                actor=request.user,
                actor_role=request.admin_staff.role,
                action="PARTNER_PROVISIONED",
                object_type="Partner",
                object_id=str(partner.id),
                metadata={"domain": partner.domain}
            )
            return Response(PartnerSerializer(partner).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PartnerStatusView(APIView):
    """
    Admin API for changing partner status.
    """
    permission_classes = [IsAdminStaff, IsSuperAdmin]

    @transaction.atomic
    def patch(self, request, partner_id):
        try:
            partner = Partner.objects.get(id=partner_id)
        except Partner.DoesNotExist:
            return Response({"error": "Partner not found"}, status=status.HTTP_404_NOT_FOUND)
        
        new_status = request.data.get("status")
        valid_statuses = [s.value for s in Partner.Status]
        
        if new_status not in valid_statuses:
            return Response({"error": f"Invalid status. Must be one of: {valid_statuses}"}, status=status.HTTP_400_BAD_REQUEST)
        
        old_status = partner.status
        partner.status = new_status
        partner.save(update_fields=["status", "updated_at"])
        
        # Audit log
        AdminAuditLog.objects.create(
            actor=request.user,
            actor_role=request.admin_staff.role,
            action="PARTNER_STATUS_CHANGED",
            object_type="Partner",
            object_id=str(partner.id),
            metadata={"from": old_status, "to": new_status}
        )
        return Response({"id": str(partner.id), "status": partner.status})