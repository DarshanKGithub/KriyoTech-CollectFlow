from django.core.management.base import BaseCommand
from django.db import transaction

from admin_console.launch_pricing import SOLUTION_PLANS
from admin_console.models import Feature, Plan, PlanFeature


class Command(BaseCommand):
    help = 'Update existing solution plans with new feature entitlements from SOLUTION_PLANS.'

    @transaction.atomic
    def handle(self, *args, **options):
        catalog = list(Feature.objects.filter(is_active=True))
        keys = {feature.key for feature in catalog}
        missing = set().union(*(row['features'] for row in SOLUTION_PLANS.values())) - keys
        if missing:
            self.stdout.write(self.style.WARNING(f'Missing features in catalog: {", ".join(sorted(missing))}'))

        for slug, spec in SOLUTION_PLANS.items():
            plan = Plan.objects.filter(slug=slug).first()
            if not plan:
                self.stdout.write(self.style.WARNING(f'Plan {slug} not found, skipping.'))
                continue

            feature_map = {f.key: f for f in catalog}
            created_count = 0
            updated_count = 0

            for feature_key in spec['features']:
                feature = feature_map.get(feature_key)
                if not feature:
                    self.stdout.write(self.style.WARNING(f'Feature {feature_key} not found for plan {slug}'))
                    continue

                plan_feature, created = PlanFeature.objects.update_or_create(
                    plan=plan, feature=feature, defaults={'enabled': True}
                )
                if created:
                    created_count += 1
                else:
                    updated_count += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f'Updated {plan.name}: {created_count} new features enabled, {updated_count} existing features confirmed.'
                )
            )

        self.stdout.write(self.style.SUCCESS('Solution plan features updated.'))
