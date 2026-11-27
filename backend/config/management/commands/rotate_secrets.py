import os
import secrets
import sys
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings


class Command(BaseCommand):
    help = "Generate new secret values for rotation. Outputs shell export commands."

    def add_arguments(self, parser):
        parser.add_argument(
            "--secret-type",
            choices=["django", "fernet", "webhook", "erp", "jwt", "all"],
            default="all",
            help="Type of secret to generate",
        )
        parser.add_argument(
            "--format",
            choices=["shell", "env", "json"],
            default="shell",
            help="Output format",
        )

    def handle(self, *args, **options):
        secret_type = options["secret_type"]
        fmt = options["format"]

        results = {}

        if secret_type in ("django", "all"):
            results["DJANGO_SECRET_KEY"] = self._generate_django_secret()

        if secret_type in ("fernet", "all"):
            results["WEBHOOK_FERNET_KEY"] = self._generate_fernet_key()
            results["ERP_CREDENTIALS_KEY"] = self._generate_fernet_key()

        if secret_type in ("webhook", "all"):
            results["RAZORPAY_WEBHOOK_SECRET"] = self._generate_webhook_secret()
            results["FLEET_GPS_WEBHOOK_SECRET"] = self._generate_webhook_secret()
            results["FLEET_TRACCAR_FORWARD_SECRET"] = self._generate_hex_secret(64)
            results["WHATSAPP_VERIFY_TOKEN"] = self._generate_webhook_secret()
            results["WHATSAPP_APP_SECRET"] = self._generate_webhook_secret()

        if secret_type in ("erp", "all"):
            results["ERP_CREDENTIALS_KEY"] = self._generate_fernet_key()

        if secret_type in ("jwt", "all"):
            results["NEXTAUTH_SECRET"] = self._generate_hex_secret(64)

        if secret_type == "all":
            results["SENTRY_DSN"] = "<set-from-sentry-dashboard>"
            results["OPENAI_API_KEY"] = "<set-from-openai-dashboard>"
            results["GEMINI_API_KEY"] = "<set-from-google-ai-studio>"
            results["GOOGLE_GMAIL_CLIENT_FILE"] = "<path-to-gmail-oauth-client-json>"
            results["GOOGLE_SIGNIN_CLIENT_FILE"] = "<path-to-google-signin-client-json>"
            results["ZOHO_SMTP_APP_PASSWORD"] = "<zoho-smtp-app-password>"
            results["RAZORPAY_KEY_ID"] = "<razorpay-key-id>"
            results["RAZORPAY_KEY_SECRET"] = "<razorpay-key-secret>"
            results["EMAIL_HOST_PASSWORD"] = "<email-host-password>"

        self._output_results(results, fmt)

    def _generate_django_secret(self):
        """Generate a Django SECRET_KEY (50+ chars, URL-safe)."""
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*(-_=+)"
        return "".join(secrets.choice(alphabet) for _ in range(64))

    def _generate_fernet_key(self):
        """Generate a Fernet-compatible key (32 bytes, URL-safe base64)."""
        from cryptography.fernet import Fernet
        return Fernet.generate_key().decode()

    def _generate_webhook_secret(self):
        """Generate a webhook signing secret (32 bytes, hex)."""
        return secrets.token_hex(32)

    def _generate_hex_secret(self, length):
        """Generate a hex-encoded secret."""
        return secrets.token_hex(length // 2)

    def _output_results(self, results, fmt):
        if fmt == "shell":
            for key, value in results.items():
                self.stdout.write(f'export {key}="{value}"')
        elif fmt == "env":
            for key, value in results.items():
                self.stdout.write(f'{key}="{value}"')
        elif fmt == "json":
            import json
            self.stdout.write(json.dumps(results, indent=2))

        self.stdout.write(self.style.SUCCESS("\nAdd these to your .env file and restart services."))
        self.stdout.write(self.style.WARNING("For production: update secrets in your secret manager (AWS Secrets Manager, HashiCorp Vault, etc.)"))