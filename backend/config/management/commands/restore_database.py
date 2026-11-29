"""
Restore Database Management Command

Restores a database from a backup file.
"""
import os
import gzip
import subprocess
from datetime import datetime
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.conf import settings

from config.secrets import get_secret


class Command(BaseCommand):
    help = "Restore a database from a backup file"

    def add_arguments(self, parser):
        parser.add_argument(
            "backup_file",
            help="Path to backup file (.sql, .sql.gz, .dump, .dump.gz)",
        )
        parser.add_argument(
            "--database",
            default="default",
            help="Database to restore (default: default)",
        )
        parser.add_argument(
            "--drop-existing",
            action="store_true",
            default=False,
            help="Drop existing database before restore",
        )
        parser.add_argument(
            "--skip-extensions",
            action="store_true",
            default=False,
            help="Skip extension creation (useful for RDS)",
        )
        parser.add_argument(
            "--list-backups",
            action="store_true",
            default=False,
            help="List available backups in output directory",
        )
        parser.add_argument(
            "--output-dir",
            default=getattr(settings, "BACKUP_OUTPUT_DIR", "/tmp/kriyopay_backups"),
            help="Directory containing backup files",
        )
        parser.add_argument(
            "--s3-bucket",
            default=getattr(settings, "BACKUP_S3_BUCKET", ""),
            help="Download from S3 bucket",
        )
        parser.add_argument(
            "--s3-prefix",
            default=getattr(settings, "BACKUP_S3_PREFIX", "kriyopay/backups/"),
            help="S3 key prefix",
        )

    def handle(self, *args, **options):
        if options["list_backups"]:
            self._list_backups(options["output_dir"])
            return
        
        backup_file = Path(options["backup_file"])
        database = options["database"]
        drop_existing = options["drop_existing"]
        skip_extensions = options["skip_extensions"]
        s3_bucket = options["s3_bucket"]
        s3_prefix = options["s3_prefix"]
        
        # Download from S3 if specified
        if s3_bucket:
            backup_file = self._download_from_s3(backup_file, s3_bucket, s3_prefix)
        
        # Verify backup file exists
        if not backup_file.exists():
            raise CommandError(f"Backup file not found: {backup_file}")
        
        db_config = settings.DATABASES.get(database)
        if not db_config:
            raise CommandError(f"Database '{database}' not found in settings.DATABASES")
        
        # Get database credentials
        db_host = db_config.get("HOST", "localhost")
        db_port = db_config.get("PORT", "5432")
        db_name = db_config.get("NAME")
        db_user = db_config.get("USER", "postgres")
        db_password = get_secret(f"database/{database}/password", default=db_config.get("PASSWORD"))
        
        if not db_password:
            raise CommandError(f"No password for database '{database}'")
        
        self.stdout.write(f"Restoring database '{database}' from {backup_file}...")
        
        # Drop existing database if requested
        if drop_existing:
            self._drop_database(db_host, db_port, db_user, db_password, db_name)
            self._create_database(db_host, db_port, db_user, db_password, db_name)
        
        # Determine file format and restore
        if backup_file.suffix == ".gz":
            self._restore_compressed(backup_file, db_host, db_port, db_user, db_password, db_name, skip_extensions)
        else:
            self._restore_uncompressed(backup_file, db_host, db_port, db_user, db_password, db_name, skip_extensions)
        
        self.stdout.write(self.style.SUCCESS(f"Database '{database}' restored successfully from {backup_file}"))
    
    def _list_backups(self, output_dir):
        """List available backup files."""
        output_path = Path(output_dir)
        if not output_path.exists():
            self.stdout.write(f"Backup directory not found: {output_dir}")
            return
        
        backups = list(output_path.glob("*.sql*")) + list(output_path.glob("*.dump*"))
        backups.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        
        if not backups:
            self.stdout.write("No backup files found")
            return
        
        self.stdout.write(f"Found {len(backups)} backup file(s):\n")
        for f in backups:
            size = f.stat().st_size
            mtime = datetime.fromtimestamp(f.stat().st_mtime)
            self.stdout.write(f"  {f.name}  ({size:,} bytes, {mtime.strftime('%Y-%m-%d %H:%M:%S')})")
    
    def _download_from_s3(self, backup_file, bucket, prefix):
        """Download backup file from S3."""
        self.stdout.write(f"Downloading {backup_file.name} from s3://{bucket}/{prefix}...")
        
        try:
            import boto3
            from botocore.exceptions import ClientError
            
            s3_access_key = get_secret("s3/access_key")
            s3_secret_key = get_secret("s3/secret_key")
            s3_region = get_secret("s3/region", default="us-east-1")
            s3_endpoint = get_secret("s3/endpoint_url")
            
            if not all([s3_access_key, s3_secret_key]):
                raise CommandError("S3 credentials not found in secret manager")
            
            session = boto3.session.Session()
            s3_client = session.client(
                "s3",
                region_name=s3_region,
                aws_access_key_id=s3_access_key,
                aws_secret_access_key=s3_secret_key,
                endpoint_url=s3_endpoint if s3_endpoint else None
            )
            
            s3_key = f"{prefix}{backup_file.name}"
            local_path = Path("/tmp") / backup_file.name
            
            s3_client.download_file(bucket, s3_key, str(local_path))
            self.stdout.write(self.style.SUCCESS(f"Downloaded to {local_path}"))
            return local_path
            
        except ImportError:
            raise CommandError("boto3 not installed")
        except Exception as e:
            raise CommandError(f"S3 download failed: {e}")
    
    def _drop_database(self, host, port, user, password, db_name):
        """Drop existing database."""
        self.stdout.write(f"Dropping database '{db_name}'...")
        
        env = os.environ.copy()
        env["PGPASSWORD"] = password
        
        cmd = [
            "dropdb",
            "-h", host,
            "-p", str(port),
            "-U", user,
            "--if-exists",
            db_name,
        ]
        
        subprocess.run(cmd, env=env, check=True)
        self.stdout.write(self.style.SUCCESS(f"Dropped database '{db_name}'"))
    
    def _create_database(self, host, port, user, password, db_name):
        """Create new database."""
        self.stdout.write(f"Creating database '{db_name}'...")
        
        env = os.environ.copy()
        env["PGPASSWORD"] = password
        
        cmd = [
            "createdb",
            "-h", host,
            "-p", str(port),
            "-U", user,
            db_name,
        ]
        
        subprocess.run(cmd, env=env, check=True)
        self.stdout.write(self.style.SUCCESS(f"Created database '{db_name}'"))
    
    def _restore_uncompressed(self, backup_file, host, port, user, password, db_name, skip_extensions):
        """Restore from uncompressed backup file."""
        self.stdout.write(f"Restoring from {backup_file}...")
        
        env = os.environ.copy()
        env["PGPASSWORD"] = password
        
        cmd = [
            "pg_restore",
            "-h", host,
            "-p", str(port),
            "-U", user,
            "-d", db_name,
            "-v",
            "--no-owner",
            "--no-acl",
        ]
        
        if skip_extensions:
            cmd.append("--no-extensions")
        
        cmd.append(str(backup_file))
        
        subprocess.run(cmd, env=env, check=True)
    
    def _restore_compressed(self, backup_file, host, port, user, password, db_name, skip_extensions):
        """Restore from compressed backup file."""
        self.stdout.write(f"Restoring from compressed {backup_file}...")
        
        # Decompress to temp file
        import tempfile
        
        with tempfile.NamedTemporaryFile(suffix=".sql", delete=False) as tmp:
            temp_path = Path(tmp.name)
        
        try:
            with gzip.open(backup_file, "rb") as f_in:
                with open(temp_path, "wb") as f_out:
                    shutil.copyfileobj(f_in, f_out)
            
            self._restore_uncompressed(temp_path, host, port, user, password, db_name, skip_extensions)
            
        finally:
            if temp_path.exists():
                temp_path.unlink()