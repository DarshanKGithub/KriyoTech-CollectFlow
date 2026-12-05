from django.db import migrations


def retire_tally_features(apps, schema_editor):
    feature = apps.get_model('admin_console', 'Feature')
    feature.objects.using(schema_editor.connection.alias).filter(
        key__in=('tally_csv_export', 'tally_xml_integration')
    ).update(is_active=False)


class Migration(migrations.Migration):
    dependencies = [('admin_console', '0012_invitation_delivery')]

    operations = [migrations.RunPython(retire_tally_features, migrations.RunPython.noop)]
