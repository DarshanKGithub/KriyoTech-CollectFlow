"""
ASGI config for KriyoPay project.
"""

import os

from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application
from django.urls import path

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# Initialize Django ASGI application early
django_asgi_app = get_asgi_application()

# Import WebSocket consumers
from apps.fleet.tracking.consumers import FleetLocationConsumer, FleetTripConsumer

from apps.core.health.views import with_mobile_realtime

# WebSocket URL patterns
websocket_urlpatterns = [
    path('api/v1/fleet/ws/location/', FleetLocationConsumer.as_asgi()),
    path('api/v1/fleet/ws/trip/<uuid:trip_id>/', FleetTripConsumer.as_asgi()),
    path('api/v1/realtime/', with_mobile_realtime(django_asgi_app)),
]

# HTTP application with mobile realtime
http_application = with_mobile_realtime(django_asgi_app)

application = ProtocolTypeRouter(
    {
        'http': http_application,
        'websocket': AuthMiddlewareStack(URLRouter(websocket_urlpatterns)),
    }
)
