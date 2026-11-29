from django.apps import AppConfig


class InvitationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.accounts.invitations'
    label = 'accounts_invitations'
    verbose_name = 'Accounts Invitations'
