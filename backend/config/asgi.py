import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from django.urls import path, re_path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Import WebSocket consumers
from fleet.consumers import FleetLocationConsumer, FleetTripConsumer

# Initialize Django ASGI application early to ensure the AppRegistry
# is populated before importing code that may import ORM models.
django_asgi_app = get_asgi_application()

from config.mobile_realtime import with_mobile_realtime

# Wrap Django ASGI app with mobile realtime
http_application = with_mobile_realtime(django_asgi_app)

# WebSocket URL patterns
websocket_urlpatterns = [
    # GPS Location streaming
    path("api/v1/fleet/ws/location/", FleetLocationConsumer.as_asgi()),
    # Trip real-time updates
    path("api/v1/fleet/ws/trip/<uuid:trip_id>/", FleetTripConsumer.as_asgi()),
    # Legacy mobile realtime endpoint
    path("api/v1/realtime/", with_mobile_realtime(get_asgi_application())),
]

application = ProtocolTypeRouter({
    "http": http_application,
    "websocket": AuthMiddlewareStack(
        URLRouter(websocket_urlpatterns)
    ),
})