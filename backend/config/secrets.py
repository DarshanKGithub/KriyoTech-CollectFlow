"""
Secret Management Integration

Supports HashiCorp Vault and Doppler for production secret management.
Falls back to environment variables for local development.
"""
import os
import logging
from typing import Optional, Dict, Any
from functools import lru_cache

logger = logging.getLogger(__name__)


class SecretManager:
    """Unified interface for secret management across providers."""
    
    def __init__(self):
        self.provider = os.getenv("SECRET_MANAGER", "env").lower()
        self._client = None
        self._initialized = False
    
    def initialize(self):
        """Initialize the secret manager client."""
        if self._initialized:
            return
        
        if self.provider == "vault":
            self._init_vault()
        elif self.provider == "doppler":
            self._init_doppler()
        else:
            logger.info("Using environment variables for secrets (SECRET_MANAGER=env)")
        
        self._initialized = True
    
    def _init_vault(self):
        """Initialize HashiCorp Vault client."""
        try:
            import hvac
            
            vault_addr = os.getenv("VAULT_ADDR", "http://localhost:8200")
            vault_token = os.getenv("VAULT_TOKEN")
            vault_namespace = os.getenv("VAULT_NAMESPACE")
            vault_role = os.getenv("VAULT_ROLE")
            vault_mount = os.getenv("VAULT_MOUNT", "secret")
            
            if vault_token:
                # Token authentication
                self._client = hvac.Client(
                    url=vault_addr,
                    token=vault_token,
                    namespace=vault_namespace
                )
            elif vault_role:
                # AppRole authentication
                self._client = hvac.Client(url=vault_addr, namespace=vault_namespace)
                self._client.auth.approle.login(
                    role_id=vault_role,
                    secret_id=os.getenv("VAULT_SECRET_ID"),
                    mount_point=vault_mount
                )
            else:
                raise ValueError("Vault requires VAULT_TOKEN or VAULT_ROLE")
            
            if not self._client.is_authenticated():
                raise ValueError("Vault authentication failed")
            
            self._vault_mount = vault_mount
            logger.info("HashiCorp Vault client initialized")
            
        except ImportError:
            logger.warning("hvac not installed, falling back to environment variables")
            self.provider = "env"
        except Exception as e:
            logger.error(f"Vault initialization failed: {e}, falling back to env")
            self.provider = "env"
    
    def _init_doppler(self):
        """Initialize Doppler client."""
        try:
            import requests
            
            doppler_token = os.getenv("DOPPLER_TOKEN")
            doppler_project = os.getenv("DOPPLER_PROJECT", "kriyopay")
            doppler_config = os.getenv("DOPPLER_CONFIG", "production")
            
            if not doppler_token:
                raise ValueError("DOPPLER_TOKEN required for Doppler")
            
            self._client = {
                "token": doppler_token,
                "project": doppler_project,
                "config": doppler_config,
                "base_url": "https://api.doppler.com/v3"
            }
            logger.info("Doppler client initialized")
            
        except ImportError:
            logger.warning("requests not installed, falling back to environment variables")
            self.provider = "env"
        except Exception as e:
            logger.error(f"Doppler initialization failed: {e}, falling back to env")
            self.provider = "env"
    
    def get_secret(self, path: str, key: Optional[str] = None, default: Any = None) -> Any:
        """
        Get a secret value.
        
        Args:
            path: Secret path (e.g., "django/secret_key" or "database/password")
            key: Specific key within the secret (optional)
            default: Default value if secret not found
        
        Returns:
            Secret value or default
        """
        if not self._initialized:
            self.initialize()
        
        # Try provider-specific retrieval
        if self.provider == "vault" and self._client:
            return self._get_vault_secret(path, key, default)
        elif self.provider == "doppler" and self._client:
            return self._get_doppler_secret(path, key, default)
        
        # Fallback to environment variables
        env_key = path.replace("/", "_").replace("-", "_").upper()
        return os.getenv(env_key, default)
    
    def _get_vault_secret(self, path: str, key: Optional[str], default: Any) -> Any:
        """Get secret from Vault."""
        try:
            response = self._client.secrets.kv.v2.read_secret_version(
                path=path,
                mount_point=self._vault_mount
            )
            data = response["data"]["data"]
            if key:
                return data.get(key, default)
            return data
        except Exception as e:
            logger.warning(f"Vault secret read failed for {path}: {e}")
            return default
    
    def _get_doppler_secret(self, path: str, key: Optional[str], default: Any) -> Any:
        """Get secret from Doppler."""
        try:
            import requests
            
            headers = {"Authorization": f"Bearer {self._client['token']}"}
            url = f"{self._client['base_url']}/configs/config/secrets"
            params = {
                "project": self._client["project"],
                "config": self._client["config"]
            }
            
            response = requests.get(url, headers=headers, params=params, timeout=10)
            response.raise_for_status()
            secrets = response.json().get("secrets", [])
            
            for secret in secrets:
                if secret["name"] == path.split("/")[-1] or secret["name"] == path.replace("/", "_"):
                    if key and key in secret:
                        return secret[key]
                    return secret.get("raw", secret.get("computed"))
            
            return default
        except Exception as e:
            logger.warning(f"Doppler secret read failed for {path}: {e}")
            return default
    
    def get_secrets(self, path: str) -> Dict[str, Any]:
        """Get all secrets at a path."""
        if not self._initialized:
            self.initialize()
        
        if self.provider == "vault" and self._client:
            try:
                response = self._client.secrets.kv.v2.read_secret_version(
                    path=path,
                    mount_point=self._vault_mount
                )
                return response["data"]["data"]
            except Exception as e:
                logger.warning(f"Vault secrets read failed for {path}: {e}")
                return {}
        elif self.provider == "doppler" and self._client:
            try:
                import requests
                
                headers = {"Authorization": f"Bearer {self._client['token']}"}
                url = f"{self._client['base_url']}/configs/config/secrets"
                params = {
                    "project": self._client["project"],
                    "config": self._client["config"]
                }
                
                response = requests.get(url, headers=headers, params=params, timeout=10)
                response.raise_for_status()
                secrets = response.json().get("secrets", [])
                
                result = {}
                for secret in secrets:
                    if secret["name"].startswith(path.replace("/", "_")):
                        result[secret["name"]] = secret.get("raw", secret.get("computed"))
                return result
            except Exception as e:
                logger.warning(f"Doppler secrets read failed for {path}: {e}")
                return {}
        
        # Fallback: try to construct from env vars
        prefix = path.replace("/", "_").replace("-", "_").upper() + "_"
        result = {}
        for key, value in os.environ.items():
            if key.startswith(prefix):
                result[key[len(prefix):].lower()] = value
        return result
    
    def write_secret(self, path: str, data: Dict[str, Any]) -> bool:
        """Write a secret (Vault only)."""
        if not self._initialized:
            self.initialize()
        
        if self.provider != "vault" or not self._client:
            logger.warning("Secret write only supported with Vault")
            return False
        
        try:
            self._client.secrets.kv.v2.create_or_update_secret(
                path=path,
                secret=data,
                mount_point=self._vault_mount
            )
            return True
        except Exception as e:
            logger.error(f"Vault secret write failed for {path}: {e}")
            return False
    
    def delete_secret(self, path: str) -> bool:
        """Delete a secret (Vault only)."""
        if not self._initialized:
            self.initialize()
        
        if self.provider != "vault" or not self._client:
            logger.warning("Secret delete only supported with Vault")
            return False
        
        try:
            self._client.secrets.kv.v2.delete_metadata_and_all_versions(
                path=path,
                mount_point=self._vault_mount
            )
            return True
        except Exception as e:
            logger.error(f"Vault secret delete failed for {path}: {e}")
            return False


# Global instance
secret_manager = SecretManager()


def get_secret(path: str, key: Optional[str] = None, default: Any = None) -> Any:
    """Convenience function to get a secret."""
    return secret_manager.get_secret(path, key, default)


def get_secrets(path: str) -> Dict[str, Any]:
    """Convenience function to get all secrets at a path."""
    return secret_manager.get_secrets(path)


# Initialize on import for backward compatibility
def init_secrets():
    """Initialize secret manager (call during Django startup)."""
    secret_manager.initialize()


# Alias for backwards compatibility
SecretBackend = secret_manager