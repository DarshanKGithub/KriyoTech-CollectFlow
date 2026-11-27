"""
Field-level encryption for PII data using Fernet symmetric encryption.
Supports key rotation via key versions.
"""
import base64
import os
from typing import Optional
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class FieldEncryption:
    """
    Handles field-level encryption with key versioning for rotation.
    """

    _fernet_cache: dict[str, Fernet] = {}

    def __init__(self, key_setting: str = "FIELD_ENCRYPTION_KEY"):
        self.key_setting = key_setting
        self._current_key_version = getattr(settings, "FIELD_ENCRYPTION_CURRENT_VERSION", 1)

    def _get_key(self, version: Optional[int] = None) -> bytes:
        """Get encryption key for a specific version."""
        version = version or self._current_key_version
        setting_name = f"{self.key_setting}_V{version}" if version > 1 else self.key_setting
        key = getattr(settings, setting_name, None)
        if not key:
            raise ImproperlyConfigured(f"Encryption key setting '{setting_name}' not configured")
        return key.encode() if isinstance(key, str) else key

    def _get_fernet(self, version: Optional[int] = None) -> Fernet:
        """Get cached Fernet instance for a key version."""
        version = version or self._current_key_version
        if version not in self._fernet_cache:
            key = self._get_key(version)
            # Ensure key is 32 bytes URL-safe base64
            if len(key) != 32:
                # Derive 32-byte key from provided key
                import hashlib
                key = base64.urlsafe_b64encode(hashlib.sha256(key).digest())
            self._fernet_cache[version] = Fernet(key)
        return self._fernet_cache[version]

    def encrypt(self, value: str, version: Optional[int] = None) -> str:
        """Encrypt a string value. Returns version-prefixed ciphertext."""
        if not value:
            return ""
        version = version or self._current_key_version
        fernet = self._get_fernet(version)
        ciphertext = fernet.encrypt(value.encode())
        # Prefix with version: v1:ciphertext
        return f"v{version}:{ciphertext.decode()}"

    def decrypt(self, value: str) -> str:
        """Decrypt a version-prefixed ciphertext."""
        if not value:
            return ""
        if not value.startswith("v"):
            # Legacy unversioned ciphertext - try current key
            try:
                return self._get_fernet().decrypt(value.encode()).decode()
            except InvalidToken:
                raise ValueError("Unable to decrypt: invalid token or key mismatch")
        try:
            version_str, ciphertext = value.split(":", 1)
            version = int(version_str[1:])
        except (ValueError, IndexError):
            raise ValueError(f"Invalid encrypted value format: {value[:20]}...")
        fernet = self._get_fernet(version)
        return fernet.decrypt(ciphertext.encode()).decode()

    def reencrypt(self, value: str, target_version: Optional[int] = None) -> str:
        """Re-encrypt value to target version (for key rotation)."""
        plaintext = self.decrypt(value)
        return self.encrypt(plaintext, target_version)


# Global instance
field_encryption = FieldEncryption()


class EncryptedFieldMixin:
    """
    Mixin for models to add encrypted field support.
    Usage:
        class MyModel(models.Model, EncryptedFieldMixin):
            ssn = models.TextField(blank=True)
            _encrypted_fields = ['ssn']

            def save(self, *args, **kwargs):
                self.encrypt_fields()
                super().save(*args, **kwargs)

            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.decrypt_fields()
    """

    _encrypted_fields: list[str] = []

    def encrypt_fields(self):
        """Encrypt all fields listed in _encrypted_fields."""
        for field_name in self._encrypted_fields:
            value = getattr(self, field_name, None)
            if value and not self._is_encrypted(value):
                setattr(self, field_name, field_encryption.encrypt(value))

    def decrypt_fields(self):
        """Decrypt all fields listed in _encrypted_fields."""
        for field_name in self._encrypted_fields:
            value = getattr(self, field_name, None)
            if value and self._is_encrypted(value):
                try:
                    setattr(self, field_name, field_encryption.decrypt(value))
                except Exception:
                    # If decryption fails, leave as-is (may be legacy/unencrypted)
                    pass

    def _is_encrypted(self, value: str) -> bool:
        """Check if value appears to be encrypted."""
        return value.startswith("v") and ":" in value


def generate_field_encryption_key() -> str:
    """Generate a new Fernet-compatible encryption key."""
    return Fernet.generate_key().decode()


def rotate_field_encryption(model_class, field_name: str, batch_size: int = 100):
    """
    Re-encrypt all values of a field to the current key version.
    Use during key rotation.
    """
    from django.db import transaction

    qs = model_class.objects.exclude(**{f"{field_name}__exact": ""}).exclude(**{f"{field_name}__isnull": True})
    total = qs.count()
    updated = 0

    for obj in qs.iterator(chunk_size=batch_size):
        value = getattr(obj, field_name)
        if value and field_encryption._is_encrypted(value):
            try:
                # Decrypt with old key, encrypt with new key
                plaintext = field_encryption.decrypt(value)
                new_value = field_encryption.encrypt(plaintext)
                setattr(obj, field_name, new_value)
                obj.save(update_fields=[field_name])
                updated += 1
            except Exception as e:
                # Log but continue
                import logging
                logging.getLogger(__name__).warning(
                    f"Failed to re-encrypt {model_class.__name__}.{field_name} for pk={obj.pk}: {e}"
                )

    return {"total": total, "updated": updated}