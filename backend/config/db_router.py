"""
Database router for read replica support.
Routes read queries to replica, writes to primary.
"""

import random

from django.conf import settings


class ReadReplicaRouter:
    """
    A router to control which database is used for read/write operations.

    - Write operations (save, delete, bulk_create, etc.) go to 'default'
    - Read operations (get, filter, etc.) can go to 'replica' if available
    """

    def db_for_read(self, model, **hints):
        """Route read queries to replica if available."""
        if 'replica' in settings.DATABASES:
            # Optionally: route specific models or apps to replica
            # For now, route all reads to replica
            return 'replica'
        return 'default'

    def db_for_write(self, model, **hints):
        """Route write queries to primary."""
        return 'default'

    def allow_relation(self, obj1, obj2, **hints):
        """Allow relations between objects from different databases."""
        return True

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """Only run migrations on primary database."""
        return db == 'default'


class WeightedReadReplicaRouter:
    """
    Advanced router with weighted read distribution and failover support.
    """

    def __init__(self):
        self.replica_weight = getattr(settings, 'REPLICA_READ_WEIGHT', 0.8)  # 80% reads to replica
        self.failover_enabled = getattr(settings, 'FAILOVER_ENABLED', False)

    def db_for_read(self, model, **hints):
        """Route reads with weighted distribution."""
        if 'replica' not in settings.DATABASES:
            return 'default'

        # Check if this is a critical read that should go to primary
        if hints.get('critical_read'):
            return 'default'

        # Weighted random selection
        if random.random() < self.replica_weight:
            return 'replica'
        return 'default'

    def db_for_write(self, model, **hints):
        return 'default'

    def allow_relation(self, obj1, obj2, **hints):
        return True

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        return db == 'default'


def get_read_connection():
    """Get a connection to the read replica (or primary if unavailable)."""
    from django.db import connections

    if 'replica' in connections.databases:
        return connections['replica']
    return connections['default']


def get_write_connection():
    """Get a connection to the primary database."""
    from django.db import connections

    return connections['default']
