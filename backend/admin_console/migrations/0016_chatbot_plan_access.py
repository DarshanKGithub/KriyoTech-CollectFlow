from django.db import migrations


def update_chatbot_plan_access(apps, schema_editor):
    database = schema_editor.connection.alias
    features = apps.get_model('admin_console', 'Feature').objects.using(database)
    plans = apps.get_model('admin_console', 'Plan').objects.using(database)
    plan_features = apps.get_model('admin_console', 'PlanFeature').objects.using(database)
    audit = apps.get_model('admin_console', 'AdminAuditLog').objects.using(database)

    feature, _ = features.get_or_create(
        key='ai_copilot', defaults={'monthly_price': 79900, 'solution_name': 'Transport'}
    )
    features.filter(pk=feature.pk).update(
        name='AI Operations Copilot & Chatbot',
        description=(
            'NVIDIA-powered workspace chat from the AI Assistant sidebar and floating chatbot. '
            'Live transport order, trip, and vehicle availability lookups follow company feature, role, and branch access.'
        ),
    )

    for plan in plans.filter(slug__in=('starter', 'standard'), is_active=True):
        row, created = plan_features.get_or_create(plan=plan, feature=feature, defaults={'enabled': True})
        if not created and row.enabled:
            continue
        if not created:
            plan_features.filter(pk=row.pk).update(enabled=True)
        audit.create(
            action='PLAN_FEATURE_UPDATED',
            object_type='Plan',
            object_id=str(plan.pk),
            reason='Include the workspace chatbot in Starter and Standard plans.',
            metadata={'plan_slug': plan.slug, 'feature': 'ai_copilot', 'enabled': True},
        )


class Migration(migrations.Migration):
    dependencies = [('admin_console', '0015_control_tower_feature')]

    operations = [migrations.RunPython(update_chatbot_plan_access, migrations.RunPython.noop)]
