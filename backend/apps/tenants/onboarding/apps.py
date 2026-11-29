from django.apps import AppConfig


class OnboardingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.tenants.onboarding'
    label = 'tenants_onboarding'
    verbose_name = 'Tenants Onboarding'
