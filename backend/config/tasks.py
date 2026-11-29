"""
Config Celery Tasks
"""
import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from celery import shared_task
from django.conf import settings

from config.secrets import get_secret
from config.management.commands.backup_database import Command as BackupCommand


@shared_task(bind=True, max_retries=3)
def backup_database(self, databases=None, compress=True, upload_s3=False, s3_bucket=None, s3_prefix=None, retention_days=None):
    """
    Create database backup and optionally upload to S3.
    
    This task replicates the backup_database management command as a Celery task.
    """
    if databases is None:
        databases = ["default"]
    
    if s3_bucket is None:
        s3_bucket = getattr(settings, "BACKUP_S3_BUCKET", "")
    
    if s3_prefix is None:
        s3_prefix = getattr(settings, "BACKUP_S3_PREFIX", "kriyopay/backups/")
    
    if retention_days is None:
        retention_days = getattr(settings, "BACKUP_RETENTION_DAYS", 30)
    
    output_dir = Path(getattr(settings, "BACKUP_OUTPUT_DIR", "/tmp/kriyopay_backups"))
    output_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_files = []
    
    for db_name in databases:
        db_config = settings.DATABASES.get(db_name)
        if not db_config:
            return {"status": "error", "message": f"Database '{db_name}' not found"}
        
        db_host = db_config.get("HOST", "localhost")
        db_port = db_config.get("PORT", "5432")
        db_name_cfg = db_config.get("NAME")
        db_user = db_config.get("USER", "postgres")
        
        db_password = get_secret(f"database/{db_name}/password", default=db_config.get("PASSWORD"))
        
        if not db_password:
            return {"status": "error", "message": f"No password for database '{db_name}'"}
        
        backup_name = f"{db_name}_{timestamp}.sql"
        backup_path = output_dir / backup_name
        
        # Run pg_dump
        env = os.environ.copy()
        env["PGPASSWORD"] = db_password
        
        cmd = [
            "pg_dump",
            "-h", db_host,
            "-p", str(db_port),
            "-U", db_user,
            "-d", db_name_cfg,
            "-Fc",  # Custom format (compressed)
            "-f", str(backup_path),
        ]
        
        try:
            result = subprocess.run(cmd, env=env, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as e:
            return {"status": "error", "database": db_name, "message": f"pg_dump failed: {e.stderr}"}
        
        # Compress
        import gzip
        import shutil
        
        compressed_path = backup_path.with_suffix(".sql.gz")
        with open(backup_path, "rb") as f_in:
            with gzip.open(compressed_path, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
        backup_path.unlink()
        
        backup_files.append(compressed_path)
    
    # Upload to S3 if requested
    if upload_s3 and backup_files and s3_bucket:
        _upload_to_s3(backup_files, s3_bucket, s3_prefix)
    
    # Cleanup old backups
    _cleanup_old_backups(output_dir, retention_days)
    
    return {
        "status": "success",
        "files": [f.name for f in backup_files],
        "count": len(backup_files)
    }


def _upload_to_s3(files, bucket, prefix):
    """Upload backup files to S3."""
    try:
        import boto3
        from botocore.exceptions import ClientError
        
        s3_access_key = get_secret("s3/access_key")
        s3_secret_key = get_secret("s3/secret_key")
        s3_region = get_secret("s3/region", default="us-east-1")
        s3_endpoint = get_secret("s3/endpoint_url")
        
        if not all([s3_access_key, s3_secret_key]):
            return
        
        session = boto3.session.Session()
        s3_client = session.client(
            "s3",
            region_name=s3_region,
            aws_access_key_id=s3_access_key,
            aws_secret_access_key=s3_secret_key,
            endpoint_url=s3_endpoint if s3_endpoint else None
        )
        
        for file_path in files:
            s3_key = f"{prefix}{file_path.name}"
            s3_client.upload_file(str(file_path), bucket, s3_key)
            
    except ImportError:
        pass
    except Exception:
        pass


def _cleanup_old_backups(output_dir, retention_days):
    """Delete backup files older than retention_days."""
    cutoff = datetime.now() - timedelta(days=retention_days)
    deleted = 0
    
    for file_path in output_dir.glob("*.sql.gz"):
        try:
            mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
            if mtime < cutoff:
                file_path.unlink()
                deleted += 1
        except Exception:
            pass
    
    return deleted