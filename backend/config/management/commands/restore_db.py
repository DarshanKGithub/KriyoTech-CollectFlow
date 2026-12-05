"""
Management command to restore database from backup.
"""

import gzip
import os
import subprocess

from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Restore database from a pg_dump backup file'

    def add_arguments(self, parser):
        parser.add_argument(
            'backup_file',
            help='Path to backup file (.sql or .sql.gz)',
        )
        parser.add_argument(
            '--confirm',
            action='store_true',
            help='Confirm destructive restore operation',
        )
        parser.add_argument(
            '--drop-existing',
            action='store_true',
            help='Drop existing database objects before restore',
        )

    def handle(self, *args, **options):
        backup_file = options['backup_file']
        confirm = options['confirm']
        drop_existing = options['drop_existing']

        if not os.path.exists(backup_file):
            self.stderr.write(f'Backup file not found: {backup_file}')
            return 1

        if not confirm:
            self.stderr.write('This will OVERWRITE the current database. Use --confirm to proceed.')
            return 1

        db_settings = settings.DATABASES['default']
        db_name = db_settings['NAME']
        db_user = db_settings['USER']
        db_host = db_settings['HOST']
        db_port = db_settings['PORT']
        db_password = db_settings['PASSWORD']

        self.stdout.write(f'Restoring database {db_name} from {backup_file}')

        env = os.environ.copy()
        env['PGPASSWORD'] = db_password

        # Handle compressed files
        if backup_file.endswith('.gz'):
            self.stdout.write('Decompressing backup...')
            decompressed = backup_file[:-3]
            with gzip.open(backup_file, 'rb') as f_in, open(decompressed, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
            backup_file = decompressed
            cleanup_decompressed = True
        else:
            cleanup_decompressed = False

        try:
            cmd = [
                'psql',
                '-h',
                db_host,
                '-p',
                str(db_port),
                '-U',
                db_user,
                '-d',
                db_name,
                '-f',
                backup_file,
                '-v',
                'ON_ERROR_STOP=1',
            ]

            if drop_existing:
                # First drop all objects
                drop_cmd = [
                    'psql',
                    '-h',
                    db_host,
                    '-p',
                    str(db_port),
                    '-U',
                    db_user,
                    '-d',
                    db_name,
                    '-c',
                    'DROP SCHEMA public CASCADE; CREATE SCHEMA public;',
                ]
                self.stdout.write('Dropping existing schema...')
                subprocess.run(drop_cmd, env=env, check=True, capture_output=True, text=True)

            self.stdout.write('Running restore...')
            result = subprocess.run(cmd, env=env, capture_output=True, text=True)

            if result.returncode != 0:
                self.stderr.write(f'Restore failed: {result.stderr}')
                return 1

            self.stdout.write(self.style.SUCCESS('Database restored successfully'))

        except subprocess.CalledProcessError as e:
            self.stderr.write(f'Restore failed: {e.stderr}')
            return 1
        finally:
            if cleanup_decompressed and os.path.exists(backup_file):
                os.remove(backup_file)

        return 0


import shutil
