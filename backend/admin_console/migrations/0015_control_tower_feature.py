from django.db import migrations


def add_control_tower(apps, schema_editor):
    feature = apps.get_model('admin_console', 'Feature')
    feature.objects.using(schema_editor.connection.alias).get_or_create(
        key='control_tower',
        defaults={'name': 'Control Tower', 'solution_name': 'Transport', 'sort_order': 100},
    )


class Migration(migrations.Migration):
    dependencies = [('admin_console', '0014_enforce_mfa_existing_staff')]

    operations = [migrations.RunPython(add_control_tower, migrations.RunPython.noop)]
