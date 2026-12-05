"""
Configuration schema validation and serialization.
Provides Pydantic models for configuration validation and serialization.
"""

from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, validator


class FeatureSource(str, Enum):
    """Enumeration of feature configuration sources."""

    PLAN = 'plan'
    OVERRIDE = 'override'
    DEFAULT = 'default'


class FeatureOverrideStatus(str, Enum):
    """Enumeration of feature override statuses."""

    ACTIVE = 'active'
    EXPIRED = 'expired'
    PENDING = 'pending'


class TenantConfiguration(BaseModel):
    """Pydantic model for tenant configuration."""

    tenant_id: str
    tenant_name: str
    subscription: dict[str, Any]
    features: dict[str, dict[str, Any]]
    updated_at: str

    @validator('updated_at')
    def validate_updated_at(cls, v):
        """Validate that updated_at is a valid ISO datetime string."""
        try:
            datetime.fromisoformat(v.replace('Z', '+00:00'))
            return v
        except ValueError as cause:
            raise ValueError('updated_at must be a valid ISO datetime string') from cause


class FeatureOverrideCreate(BaseModel):
    """Pydantic model for creating a feature override."""

    feature_key: str = Field(..., description='The feature key to override')
    enabled: bool = Field(..., description='Whether the feature is enabled')
    limit_value: int | None = Field(None, description='Feature limit value')
    limit_period: str = Field('', description='Feature limit period')
    reason: str = Field(..., description='Reason for the override')
    expires_at: str | None = Field(None, description='Override expiration date (ISO format)')
    created_by: str | None = Field(None, description='User who created the override')

    @validator('reason')
    def validate_reason(cls, v):
        """Validate that reason meets minimum requirements."""
        if len(v.strip()) < 8:
            raise ValueError('reason must be at least 8 characters')
        return v.strip()

    @validator('limit_value')
    def validate_limit_value(cls, v):
        """Validate limit_value if provided."""
        if v is not None and v < 0:
            raise ValueError('limit_value must be non-negative')
        return v

    @validator('expires_at')
    def validate_expires_at(cls, v):
        """Validate expires_at if provided."""
        if not v:
            return v

        try:
            expires_at = datetime.fromisoformat(v.replace('Z', '+00:00'))
            if expires_at <= datetime.now(UTC):
                raise ValueError('expires_at must be in the future')
            return v
        except ValueError as e:
            raise ValueError(f'Invalid expires_at format: {str(e)}') from e


class FeatureOverrideUpdate(BaseModel):
    """Pydantic model for updating a feature override."""

    feature_key: str | None = None
    enabled: bool | None = None
    limit_value: int | None = None
    limit_period: str | None = None
    reason: str | None = None
    expires_at: str | None = None
    created_by: str | None = None

    @validator('reason')
    def validate_reason(cls, v):
        """Validate that reason meets minimum requirements if provided."""
        if v is not None and len(v.strip()) < 8:
            raise ValueError('reason must be at least 8 characters')
        return v.strip() if v else v

    @validator('limit_value')
    def validate_limit_value(cls, v):
        """Validate limit_value if provided."""
        if v is not None and v < 0:
            raise ValueError('limit_value must be non-negative')
        return v

    @validator('expires_at')
    def validate_expires_at(cls, v):
        """Validate expires_at if provided."""
        if not v:
            return v

        try:
            expires_at = datetime.fromisoformat(v.replace('Z', '+00:00'))
            if expires_at <= datetime.now(UTC):
                raise ValueError('expires_at must be in the future')
            return v
        except ValueError as e:
            raise ValueError(f'Invalid expires_at format: {str(e)}') from e


class ConfigurationDiff(BaseModel):
    """Pydantic model for configuration diff between tenants."""

    only_in_tenant1: dict[str, dict[str, Any]]
    only_in_tenant2: dict[str, dict[str, Any]]
    different_in_both: dict[str, dict[str, Any]]
    same_in_both: dict[str, dict[str, Any]]


class ConfigurationReport(BaseModel):
    """Pydantic model for configuration report."""

    tenant_id: str
    tenant_name: str
    subscription_info: dict[str, Any]
    feature_summary: dict[str, Any]
    detailed_features: dict[str, dict[str, Any]]
    configuration_age: int | None


class ConfigurationHistory(BaseModel):
    """Pydantic model for configuration history."""

    tenant_id: str
    overrides: list[dict[str, Any]]


class BulkUpdateResult(BaseModel):
    """Pydantic model for bulk update results."""

    tenant_id: str
    results: list[dict[str, Any]]
    errors: list[dict[str, Any]]
    success_count: int
    error_count: int
    success_rate: float = Field(..., description='Success rate percentage')

    @validator('success_rate')
    def calculate_success_rate(cls, v, values):
        """Calculate success rate."""
        if 'success_count' in values and 'error_count' in values:
            total = values['success_count'] + values['error_count']
            if total > 0:
                return (values['success_count'] / total) * 100
        return 0.0


class FeatureValidationResult(BaseModel):
    """Pydantic model for feature validation results."""

    feature_key: str
    status: str
    error: str | None = None


class ConfigurationError(BaseModel):
    """Pydantic model for configuration errors."""

    error_code: str
    message: str
    field: str | None = None
    value: str | None = None
    suggested_action: str | None = None

    @classmethod
    def create(
        cls,
        error_code: str,
        message: str,
        field: str | None = None,
        value: str | None = None,
        suggested_action: str | None = None,
    ):
        """Create a configuration error."""
        return cls(error_code=error_code, message=message, field=field, value=value, suggested_action=suggested_action)


class ValidationResult(BaseModel):
    """Pydantic model for validation results."""

    is_valid: bool
    errors: list[ConfigurationError]
    warnings: list[ConfigurationError]

    @classmethod
    def success(cls):
        """Create a successful validation result."""
        return cls(is_valid=True, errors=[], warnings=[])

    @classmethod
    def failure(cls, errors: list[ConfigurationError], warnings: list[ConfigurationError] = None):
        """Create a failed validation result."""
        return cls(is_valid=False, errors=errors, warnings=warnings or [])


class ConfigurationTemplate(BaseModel):
    """Pydantic model for configuration templates."""

    name: str
    description: str
    features: dict[str, dict[str, Any]]
    created_by: str
    created_at: str
    is_public: bool = True
    tags: list[str] = []

    @validator('created_at')
    def validate_created_at(cls, v):
        """Validate that created_at is a valid ISO datetime string."""
        try:
            datetime.fromisoformat(v.replace('Z', '+00:00'))
            return v
        except ValueError as cause:
            raise ValueError('created_at must be a valid ISO datetime string') from cause


class FeatureOverrideResponse(BaseModel):
    """Pydantic model for feature override API responses."""

    feature_key: str
    enabled: bool
    override_id: str
    status: str
    created_at: str
    expires_at: str | None = None
    reason: str
    limit_value: int | None = None
    source: FeatureSource
    plan_name: str | None = None

    @classmethod
    def from_override(cls, override):
        """Create a response from a TenantFeatureOverride model."""
        return cls(
            feature_key=override.feature.key,
            enabled=override.enabled,
            override_id=str(override.id),
            status='active' if (not override.expires_at or override.expires_at > datetime.now(UTC)) else 'expired',
            created_at=override.created_at.isoformat(),
            expires_at=override.expires_at.isoformat() if override.expires_at else None,
            reason=override.reason,
            limit_value=override.limit_value,
            source=FeatureSource.OVERRIDE,
            plan_name=None,  # Would need to fetch plan name if needed
        )
