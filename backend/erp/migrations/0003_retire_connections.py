from django.db import migrations
from django.utils import timezone


def retire_connections(apps, schema_editor):
    database = schema_editor.connection.alias
    retired_at = timezone.now()
    connection = apps.get_model("erp", "ERPConnection")
    run = apps.get_model("erp", "ERPSyncRun")

    connection.objects.using(database).filter(enabled=True).update(
        enabled=False, updated_at=retired_at
    )
    run.objects.using(database).filter(status__in=("QUEUED", "RUNNING")).update(
        status="FAILED", error="ERP connections have been retired.", finished_at=retired_at
    )


class Migration(migrations.Migration):
    dependencies = [("erp", "0002_alter_erpconnection_provider")]

    operations = [migrations.RunPython(retire_connections, migrations.RunPython.noop)]
