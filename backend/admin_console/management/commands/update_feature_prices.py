from django.core.management.base import BaseCommand

from admin_console.models import Feature
from admin_console.solution_catalog import STARTING_MONTHLY_PRICES


class Command(BaseCommand):
    help = 'Update feature monthly prices from STARTING_MONTHLY_PRICES catalog.'

    def handle(self, *args, **options):
        updated = 0
        for key, price in STARTING_MONTHLY_PRICES.items():
            feature = Feature.objects.filter(key=key).first()
            if feature:
                if feature.monthly_price != price:
                    feature.monthly_price = price
                    feature.save(update_fields=['monthly_price'])
                    self.stdout.write(f'Updated {key}: {price}')
                    updated += 1
            else:
                self.stdout.write(self.style.WARNING(f'Feature not found: {key}'))

        self.stdout.write(self.style.SUCCESS(f'Updated {updated} feature prices.'))
