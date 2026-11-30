"""
Branch-scoping utilities for ViewSets.

This module provides reusable mixins and functions to enforce branch-level
data isolation across all tenant-scoped ViewSets.

Usage:
    class MyViewSet(BranchScopedViewSetMixin, viewsets.ModelViewSet):
        queryset = MyModel.objects.all()
        # Automatically filters by user's assigned branches when branch_scope_enabled
"""

from uuid import UUID

from django.db.models import Q
from rest_framework.exceptions import PermissionDenied, ValidationError


def get_user_assigned_branches(request):
    """
    Get the branch IDs assigned to the current user's membership.
    Returns empty queryset if branch scoping is not enabled.
    """
    membership = getattr(request, "membership", None)
    if not membership or not membership.branch_scope_enabled:
        return None  # None means no branch filtering (user sees all branches)
    
    from accounts.models import BranchMembership
    return BranchMembership.objects.filter(
        membership=membership,
        is_active=True,
        branch__active=True
    ).values_list("branch_id", flat=True)


def apply_branch_filter(queryset, request, branch_field="branch"):
    """
    Apply branch filtering to a queryset based on user's branch assignments.
    
    Args:
        queryset: The queryset to filter
        request: The HTTP request with membership attached
        branch_field: The field name on the model that references Branch (default: "branch")
    
    Returns:
        Filtered queryset (or original if branch scoping not enabled)
    """
    assigned_branches = get_user_assigned_branches(request)
    if assigned_branches is None:
        return queryset  # No branch scoping, return all
    
    # Filter by branch
    filter_kwargs = {f"{branch_field}_id__in": assigned_branches}
    return queryset.filter(**filter_kwargs)


def get_branch_from_request(request, branch_param="branch"):
    """
    Get branch from request query params or headers.
    Returns branch ID string or None.
    """
    # Check query params first
    branch_id = request.query_params.get(branch_param)
    if branch_id:
        return branch_id
    
    # Check X-Branch header
    branch_id = request.headers.get("X-Branch")
    if branch_id:
        return branch_id
    
    return None


def validate_branch_access(request, branch_id, tenant):
    """
    Validate that the user has access to the specified branch.
    Raises PermissionDenied if not authorized.
    """
    if not branch_id:
        return None
    
    from tenants.models import Branch
    branch = Branch.objects.filter(tenant=tenant, id=branch_id, active=True).first()
    if not branch:
        raise PermissionDenied("Branch not found or inactive.")
    
    assigned_branches = get_user_assigned_branches(request)
    if assigned_branches is not None and branch_id not in assigned_branches:
        raise PermissionDenied("You do not have access to this branch.")
    
    return branch


def get_selected_branch(request):
    value = get_branch_from_request(request)
    if not value:
        return None
    try:
        branch_id = UUID(value)
    except ValueError:
        raise ValidationError({"branch": "Choose a valid branch."}) from None
    return validate_branch_access(request, branch_id, request.tenant)


def scope_to_selected_branch(queryset, request, branch_field="branch"):
    queryset = apply_branch_filter(queryset, request, branch_field)
    branch = get_selected_branch(request)
    return queryset.filter(**{branch_field: branch}) if branch else queryset


class BranchScopedViewSetMixin:
    """
    Mixin to automatically apply branch filtering to ViewSet querysets.
    
    Usage:
        class MyViewSet(BranchScopedViewSetMixin, viewsets.ModelViewSet):
            queryset = MyModel.objects.all()
            branch_field = "branch"  # Optional, defaults to "branch"
    
    The mixin will:
    1. Filter list/retrieve querysets by user's assigned branches
    2. Validate branch access on create/update operations
    3. Auto-assign default branch on create if not specified
    """
    
    branch_field = "branch"  # Override in subclass if different
    
    def get_queryset(self):
        """Apply branch filtering to the base queryset."""
        queryset = super().get_queryset()
        return apply_branch_filter(queryset, self.request, self.branch_field)
    
    def get_object(self):
        """Apply branch filtering when retrieving a single object."""
        queryset = self.get_queryset()
        return super().get_object()
    
    def perform_create(self, serializer):
        """Auto-assign branch on create if not specified."""
        branch_id = get_branch_from_request(self.request)
        if branch_id:
            branch = validate_branch_access(self.request, branch_id, self.request.tenant)
            serializer.save(**{self.branch_field: branch})
        else:
            # No branch specified - assign default branch for tenant
            from tenants.models import default_branch_for
            default_branch = default_branch_for(self.request.tenant.id)
            serializer.save(**{self.branch_field: default_branch})
    
    def perform_update(self, serializer):
        """Validate branch access on update."""
        instance = serializer.instance
        branch_id = get_branch_from_request(self.request)
        
        # If branch is being changed, validate access
        if branch_id and str(getattr(instance, f"{self.branch_field}_id", "")) != branch_id:
            branch = validate_branch_access(self.request, branch_id, self.request.tenant)
            serializer.save(**{self.branch_field: branch})
        else:
            # Validate current branch access
            current_branch_id = getattr(instance, f"{self.branch_field}_id", None)
            if current_branch_id:
                validate_branch_access(self.request, str(current_branch_id), self.request.tenant)
            serializer.save()


class BranchScopedAPIViewMixin:
    """
    Mixin for APIView classes to apply branch filtering.
    """
    
    branch_field = "branch"
    
    def get_branch_filtered_queryset(self, queryset):
        return apply_branch_filter(queryset, self.request, self.branch_field)
    
    def validate_branch_access(self, branch_id):
        return validate_branch_access(self.request, branch_id, self.request.tenant)
    
    def get_default_branch(self):
        from tenants.models import default_branch_for
        return default_branch_for(self.request.tenant.id)
