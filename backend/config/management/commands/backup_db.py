"""
Management command to create database backups.
Supports PostgreSQL pg_dump and cloud storage upload.
"""
import os
import subprocess
import gzip
import shutil
from datetime import datetime
from django.core.management.base import BaseCommand
from django.conf import settings
from django.db import connections


class Command(BaseCommand):
    help = "Create a database backup using pg_dump"

    def add_arguments(self, parser):
        parser.add_argument(
            "--output-dir",
            default="/tmp/kriyopay_backups",
            help="Directory to store backup files",
        )
        parser.add_argument(
            "--compress",
            action="store_true",
            default=True,
            help="Compress backup with gzip",
        )
        parser.add_argument(
            "--upload-to-s3",
            action="store_true",
            help="Upload backup to S3 (requires AWS CLI configured)",
        )
        parser.add_argument(
            "--s3-bucket",
            help="S3 bucket name for upload",
        )
        parser.add_argument(
            "--s3-prefix",
            default="kriyopay/backups/",
            help="S3 key prefix",
        )
        parser.add_argument(
            "--retention-days",
            type=int,
            default=30,
            help="Delete local backups older than this many days",
        )

    def handle(self, *args, **options):
        output_dir = options["output_dir"]
        compress = options["compress"]
        upload_to_s3 = options["upload_to_s3"]
        s3_bucket = options["s3_bucket"]
        s3_prefix = options["s3_prefix"]
        retention_days = options["retention_days"]

        os.makedirs(output_dir, exist_ok=True)

        db_settings = settings.DATABASES["default"]
        db_name = db_settings["NAME"]
        db_user = db_settings["USER"]
        db_host = db_settings["HOST"]
        db_port = db_settings["PORT"]
        db_password = db_settings["PASSWORD"]

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"kriyopay_{db_name}_{timestamp}.sql"
        if compress:
            filename += ".gz"
        filepath = os.path.join(output_dir, filename)

        self.stdout.write(f"Creating backup: {filepath}")

        # Build pg_dump command
        env = os.environ.copy()
        env["PGPASSWORD"] = db_password

        cmd = [
            "pg_dump",
            "-h", db_host,
            "-p", str(db_port),
            "-U", db_user,
            "-d", db_name,
            "--no-owner",
            "--no-privileges",
            "--clean",
            "--if-exists",
        ]

        try:
            if compress:
                # Pipe through gzip
                with open(filepath, "wb") as f:
                    proc = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    gzip_proc = subprocess.Popen(["gzip", "-c"], stdin=proc.stdout, stdout=f, stderr=subprocess.PIPE)
                    proc.stdout.close()
                    _, stderr = gzip_proc.communicate()
                    if gzip_proc.returncode != 0:
                        raise subprocess.CalledProcessError(gzip_proc.returncode, "gzip", stderr=stderr)
            else:
                with open(filepath, "w") as f:
                    result = subprocess.run(cmd, env=env, stdout=f, stderr=subprocess.PIPE, text=True, check=True)

            self.stdout.write(self.style.SUCCESS(f"Backup created: {filepath} ({os.path.getsize(filepath)} bytes)"))

            # Upload to S3 if requested
            if upload_to_s3 and s3_bucket:
                self._upload_to_s3(filepath, s3_bucket, s3_prefix)

            # Clean old backups
            self._cleanup_old_backups(output_dir, retention_days)

        except subprocess.CalledProcessError as e:
            self.stderr.write(f"Backup failed: {e.stderr.decode() if e.stderr else str(e)}")
            if os.path.exists(filepath):
                os.remove(filepath)
            return 1

        return 0

    def _upload_to_s3(self, filepath, bucket, prefix):
        """Upload backup to S3 using AWS CLI."""
        filename = os.path.basename(filepath)
        s3_key = f"{prefix}{filename}"

        self.stdout.write(f"Uploading to s3://{bucket}/{s3_key}...")

        cmd = ["aws", "s3", "cp", filepath, f"s3://{bucket}/{s3_key}"]
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            self.stderr.write(f"S3 upload failed: {result.stderr}")
        else:
            self.stdout.write(self.style.SUCCESS(f"Uploaded to s3://{bucket}/{s3_key}"))

    def _cleanup_old_backups(self, output_dir, retention_days):
        """Delete local backup files older than retention_days."""
        import time
        cutoff = time.time() - (retention_days * 86400)
        deleted = 0

        for filename in os.listdir(output_dir):
            filepath = os.path.join(output_dir, filename)
            if os.path.isfile(filepath) and os.path.getmtime(filepath) < cutoff:
                os.remove(filepath)
                deleted += 1

        if deleted:
            self.stdout.write(f"Cleaned up {deleted} old backup(s) older than {retention_days} days")