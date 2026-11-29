"""
Backup Database Management Command

Creates a compressed database backup and optionally uploads to S3.
"""
import os
import gzip
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.conf import settings

from config.secrets import get_secret


class Command(BaseCommand):
    help = "Create a database backup and optionally upload to S3"

    def add_arguments(self, parser):
        parser.add_argument(
            "--output-dir",
            default=getattr(settings, "BACKUP_OUTPUT_DIR", "/tmp/kriyopay_backups"),
            help="Directory to store backup files",
        )
        parser.add_argument(
            "--compress",
            action="store_true",
            default=True,
            help="Compress backup with gzip",
        )
        parser.add_argument(
            "--upload-s3",
            action="store_true",
            default=False,
            help="Upload backup to S3",
        )
        parser.add_argument(
            "--s3-bucket",
            default=getattr(settings, "BACKUP_S3_BUCKET", ""),
            help="S3 bucket for upload",
        )
        parser.add_argument(
            "--s3-prefix",
            default=getattr(settings, "BACKUP_S3_PREFIX", "kriyopay/backups/"),
            help="S3 key prefix",
        )
        parser.add_argument(
            "--retention-days",
            type=int,
            default=getattr(settings, "BACKUP_RETENTION_DAYS", 30),
            help="Delete backups older than this many days",
        )
        parser.add_argument(
            "--databases",
            nargs="+",
            default=["default"],
            help="Databases to backup (default: default)",
        )

    def handle(self, *args, **options):
        output_dir = Path(options["output_dir"])
        output_dir.mkdir(parents=True, exist_ok=True)
        
        compress = options["compress"]
        upload_s3 = options["upload_s3"]
        s3_bucket = options["s3_bucket"]
        s3_prefix = options["s3_prefix"]
        retention_days = options["retention_days"]
        databases = options["databases"]
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_files = []
        
        for db_name in databases:
            db_config = settings.DATABASES.get(db_name)
            if not db_config:
                self.stderr.write(f"Database '{db_name}' not found in settings.DATABASES")
                continue
            
            # Get database credentials
            db_host = db_config.get("HOST", "localhost")
            db_port = db_config.get("PORT", "5432")
            db_name = db_config.get("NAME")
            db_user = db_config.get("USER", "postgres")
            
            # Get password from secret manager
            db_password = get_secret(f"database/{db_name}/password", default=db_config.get("PASSWORD"))
            
            if not db_password:
                self.stderr.write(f"No password for database '{db_name}'")
                continue
            
            # Create backup filename
            backup_name = f"{db_name}_{timestamp}.sql"
            if compress:
                backup_name += ".gz"
            
            backup_path = output_dir / backup_name
            
            self.stdout.write(f"Backing up database '{db_name}' to {backup_path}...")
            
            # Run pg_dump
            env = os.environ.copy()
            env["PGPASSWORD"] = db_password
            
            cmd = [
                "pg_dump",
                "-h", db_host,
                "-p", str(db_port),
                "-U", db_user,
                "-d", db_name,
                "-Fc",  # Custom format (compressed)
                "-f", str(backup_path.with_suffix("")),  # Without .gz
            ]
            
            try:
                result = subprocess.run(cmd, env=env, check=True, capture_output=True, text=True)
                self.stdout.write(self.style.SUCCESS(f"  pg_dump completed for '{db_name}'"))
            except subprocess.CalledProcessError as e:
                self.stderr.write(f"  pg_dump failed for '{db_name}': {e.stderr}")
                if backup_path.with_suffix("").exists():
                    backup_path.with_suffix("").unlink()
                continue
            
            # Compress if requested
            if compress:
                uncompressed = backup_path.with_suffix("")
                with open(uncompressed, "rb") as f_in:
                    with gzip.open(backup_path, "wb") as f_out:
                        shutil.copyfileobj(f_in, f_out)
                uncompressed.unlink()
                self.stdout.write(f"  Compressed to {backup_path.name}")
            
            backup_files.append(backup_path)
        
        # Upload to S3 if requested
        if upload_s3 and backup_files:
            if not s3_bucket:
                self.stderr.write("S3 bucket not specified, skipping upload")
            else:
                self._upload_to_s3(backup_files, s3_bucket, s3_prefix)
        
        # Cleanup old backups
        if retention_days > 0:
            self._cleanup_old_backups(output_dir, retention_days)
        
        self.stdout.write(self.style.SUCCESS(f"Backup completed. {len(backup_files)} file(s) created."))
    
    def _upload_to_s3(self, files, bucket, prefix):
        """Upload backup files to S3."""
        self.stdout.write(f"Uploading {len(files)} file(s) to s3://{bucket}/{prefix}...")
        
        try:
            import boto3
            from botocore.exceptions import ClientError
            
            s3_access_key = get_secret("s3/access_key")
            s3_secret_key = get_secret("s3/secret_key")
            s3_region = get_secret("s3/region", default="us-east-1")
            s3_endpoint = get_secret("s3/endpoint_url")
            
            if not all([s3_access_key, s3_secret_key]):
                self.stderr.write("S3 credentials not found in secret manager")
                return
            
            session = boto3.session.Session()
            s3_client = session.client(
                "s3",
                region_name=s3_region,
                aws_access_key_id=s3_access_key,
                aws_secret_access_key=s3_secret_key,
                endpoint_url=s3_region if s3_endpoint else None
            )
            
            for file_path in files:
                s3_key = f"{prefix}{file_path.name}"
                self.stdout.write(f"  Uploading {file_path.name}...")
                
                try:
                    s3_client.upload_file(str(file_path), bucket, s3_key)
                    self.stdout.write(self.style.SUCCESS(f"  Uploaded {file_path.name}"))
                except ClientError as e:
                    self.stderr.write(f"  Failed to upload {file_path.name}: {e}")
                    
        except ImportError:
            self.stderr.write("boto3 not installed, skipping S3 upload")
        except Exception as e:
            self.stderr.write(f"S3 upload failed: {e}")
    
    def _cleanup_old_backups(self, output_dir, retention_days):
        """Delete backup files older than retention_days."""
        cutoff = datetime.now() - timedelta(days=retention_days)
        deleted = 0
        
        for file_path in output_dir.glob("*.sql*"):
            try:
                mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                if mtime < cutoff:
                    file_path.unlink()
                    self.stdout.write(f"Deleted old backup: {file_path.name}")
                    deleted += 1
            except Exception as e:
                self.stderr.write(f"Failed to delete {file_path.name}: {e}")
        
        if deleted:
            self.stdout.write(f"Cleaned up {deleted} old backup(s) older than {retention_days} days")