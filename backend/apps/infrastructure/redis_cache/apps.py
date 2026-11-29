from django.apps import AppConfig


class RedisCacheConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.infrastructure.redis_cache'
    label = 'infrastructure_redis_cache'
    verbose_name = 'Infrastructure Redis Cache'
