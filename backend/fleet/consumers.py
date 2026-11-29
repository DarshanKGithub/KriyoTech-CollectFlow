"""
WebSocket Consumers for Fleet Real-time Tracking

Provides real-time GPS location streaming and trip updates via WebSocket.
"""
import asyncio
import json
import logging
from datetime import timedelta

from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone
from django.conf import settings

from .models import FleetTrip, FleetTripLocation, FleetTripLocationSample, FleetGpsDevice

logger = logging.getLogger(__name__)


class FleetLocationConsumer(AsyncJsonWebsocketConsumer):
    """
    WebSocket consumer for real-time fleet location streaming.
    
    Clients connect with authentication, then receive real-time GPS updates
    for authorized vehicles/trips.
    """
    
    async def connect(self):
        # Extract authentication from query string or headers
        query_string = self.scope.get("query_string", b"").decode()
        auth_token = self._extract_token(query_string)
        
        if not auth_token:
            await self.close(code=4001)
            return
        
        # Verify token and get user/membership
        self.user = await self._authenticate_token(auth_token)
        if not self.user:
            await self.close(code=4001)
            return
        
        # Get tenant and membership
        self.tenant = await self._get_tenant()
        self.membership = await self._get_membership()
        
        if not self.membership or not self._has_fleet_access():
            await self.close(code=4003)
            return
        
        # Join location group
        self.location_group = f"fleet_locations_{self.tenant.id}"
        await self.channel_layer.group_add(self.location_group, self.channel_name)
        
        # Join branch-specific groups if applicable
        if self.membership.branch_scope_enabled:
            branch_ids = await self._get_assigned_branch_ids()
            for branch_id in branch_ids:
                branch_group = f"fleet_locations_{self.tenant.id}_branch_{branch_id}"
                await self.channel_layer.group_add(branch_group, self.channel_name)
        
        await self.accept()
        
        # Send initial location snapshot
        await self._send_initial_snapshot()
        
        # Start periodic location updates
        self._update_task = asyncio.create_task(self._periodic_updates())

    async def disconnect(self, close_code):
        # Leave groups
        if hasattr(self, 'location_group'):
            await self.channel_layer.group_discard(self.location_group, self.channel_name)
        
        if hasattr(self, 'membership') and self.membership.branch_scope_enabled:
            branch_ids = await self._get_assigned_branch_ids()
            for branch_id in branch_ids:
                branch_group = f"fleet_locations_{self.tenant.id}_branch_{branch_id}"
                await self.channel_layer.group_discard(branch_group, self.channel_name)
        
        # Cancel update task
        if hasattr(self, '_update_task'):
            self._update_task.cancel()
            try:
                await self._update_task
            except asyncio.CancelledError:
                pass

    async def receive_json(self, content):
        """Handle incoming messages from client."""
        message_type = content.get("type")
        
        if message_type == "subscribe":
            # Subscribe to specific trips/vehicles
            trip_ids = content.get("trip_ids", [])
            vehicle_ids = content.get("vehicle_ids", [])
            
            for trip_id in trip_ids:
                group = f"fleet_trip_{trip_id}"
                await self.channel_layer.group_add(group, self.channel_name)
            
            for vehicle_id in vehicle_ids:
                group = f"fleet_vehicle_{vehicle_id}"
                await self.channel_layer.group_add(group, self.channel_name)
            
            await self.send_json({"type": "subscribed", "trip_ids": trip_ids, "vehicle_ids": vehicle_ids})
        
        elif message_type == "unsubscribe":
            trip_ids = content.get("trip_ids", [])
            vehicle_ids = content.get("vehicle_ids", [])
            
            for trip_id in trip_ids:
                group = f"fleet_trip_{trip_id}"
                await self.channel_layer.group_discard(group, self.channel_name)
            
            for vehicle_id in vehicle_ids:
                group = f"fleet_vehicle_{vehicle_id}"
                await self.channel_layer.group_discard(group, self.channel_name)
            
            await self.send_json({"type": "unsubscribed", "trip_ids": trip_ids, "vehicle_ids": vehicle_ids})
        
        elif message_type == "ping":
            await self.send_json({"type": "pong", "timestamp": timezone.now().isoformat()})

    async def location_update(self, event):
        """Receive location update from group and send to client."""
        await self.send_json({
            "type": "location_update",
            "data": event["data"]
        })

    async def trip_update(self, event):
        """Receive trip update from group and send to client."""
        await self.send_json({
            "type": "trip_update",
            "data": event["data"]
        })

    async def _send_initial_snapshot(self):
        """Send initial location snapshot for active trips."""
        locations = await self._get_active_locations()
        await self.send_json({
            "type": "initial_snapshot",
            "data": locations
        })

    async def _periodic_updates(self):
        """Send periodic location updates."""
        try:
            while True:
                await asyncio.sleep(15)  # Update every 15 seconds
                locations = await self._get_active_locations()
                if locations:
                    await self.send_json({
                        "type": "location_snapshot",
                        "data": locations,
                        "timestamp": timezone.now().isoformat()
                    })
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Error in periodic updates: {e}")

    @database_sync_to_async
    def _extract_token(self, query_string):
        """Extract token from query string."""
        from urllib.parse import parse_qs
        params = parse_qs(query_string)
        return params.get("token", [None])[0] or params.get("access_token", [None])[0]

    @database_sync_to_async
    def _authenticate_token(self, token):
        """Verify JWT token and return user."""
        from rest_framework_simplejwt.tokens import AccessToken
        from django.contrib.auth import get_user_model
        
        User = get_user_model()
        try:
            token = AccessToken(token)
            user = User.objects.get(id=token["user_id"])
            return user
        except Exception:
            return None

    @database_sync_to_async
    def _get_tenant(self):
        """Get tenant from membership."""
        from accounts.models import Membership
        membership = Membership.objects.filter(user=self.user, is_active=True).first()
        return membership.tenant if membership else None

    @database_sync_to_async
    def _get_membership(self):
        """Get membership for user in tenant."""
        from accounts.models import Membership
        return Membership.objects.filter(user=self.user, tenant=self.tenant, is_active=True).first()

    @database_sync_to_async
    def _has_fleet_access(self):
        """Check if user has fleet access."""
        from accounts.models import Membership
        return self.membership.role in [
            Membership.Role.OWNER, Membership.Role.FINANCE, 
            "FLEET", Membership.Role.DRIVER
        ]

    @database_sync_to_async
    def _get_assigned_branch_ids(self):
        """Get branch IDs assigned to user."""
        from accounts.models import BranchMembership
        if self.membership.branch_scope_enabled:
            return list(BranchMembership.objects.filter(
                membership=self.membership, is_active=True, branch__active=True
            ).values_list("branch_id", flat=True))
        return []

    @database_sync_to_async
    def _get_active_locations(self):
        """Get latest locations for active trips in tenant."""
        from .models import FleetTripLocation
        from django.db.models import Q
        
        # Get active trips
        active_trips = FleetTrip.objects.filter(
            tenant=self.tenant,
            status__in=["IN_PROGRESS", "LOADING", "UNLOADING", "AT_PICKUP", "AT_DELIVERY"]
        )
        
        if self.membership.branch_scope_enabled:
            branch_ids = await self._get_assigned_branch_ids()
            if branch_ids:
                active_trips = active_trips.filter(branch_id__in=branch_ids)
        
        trip_ids = list(active_trips.values_list("id", flat=True))
        
        if not trip_ids:
            return []
        
        # Get latest location for each trip
        locations = FleetTripLocation.objects.filter(
            trip_id__in=trip_ids
        ).select_related("trip", "trip__vehicle", "trip__driver", "reported_by").order_by("trip_id", "-captured_at")
        
        # Get latest per trip
        latest_locations = {}
        for loc in locations:
            if loc.trip_id not in latest_locations:
                latest_locations[loc.trip_id] = loc
        
        # Format response
        result = []
        for loc in latest_locations.values():
            result.append({
                "trip_id": str(loc.trip_id),
                "trip_number": loc.trip.trip_number,
                "vehicle": {
                    "id": str(loc.trip.vehicle_id),
                    "registration": loc.trip.vehicle.registration_number if loc.trip.vehicle else None,
                } if loc.trip.vehicle else None,
                "driver": {
                    "id": str(loc.trip.driver_id),
                    "name": loc.trip.driver.name if loc.trip.driver else None,
                } if loc.trip.driver else None,
                "latitude": float(loc.latitude),
                "longitude": float(loc.longitude),
                "accuracy_m": float(loc.accuracy_m) if loc.accuracy_m else None,
                "speed_kmh": float(loc.speed_kmh) if loc.speed_kmh else None,
                "heading_degrees": float(loc.heading_degrees) if loc.heading_degrees else None,
                "ignition_on": loc.ignition_on,
                "captured_at": loc.captured_at.isoformat(),
                "received_at": loc.received_at.isoformat(),
                "source_provider": loc.source_provider,
            })
        
        return result

    def _extract_token(self, query_string):
        """Extract token from query string."""
        from urllib.parse import parse_qs
        params = parse_qs(query_string)
        return params.get("token", [None])[0] or params.get("access_token", [None])[0]


class FleetTripConsumer(AsyncJsonWebsocketConsumer):
    """
    WebSocket consumer for real-time trip updates.
    
    Provides real-time updates for a specific trip including
    location, status changes, stops, and events.
    """
    
    async def connect(self):
        self.trip_id = self.scope["url_route"]["kwargs"]["trip_id"]
        
        # Extract authentication
        query_string = self.scope.get("query_string", b"").decode()
        auth_token = self._extract_token(query_string)
        
        if not auth_token:
            await self.close(code=4001)
            return
        
        self.user = await self._authenticate_token(auth_token)
        if not self.user:
            await self.close(code=4001)
            return
        
        self.tenant = await self._get_tenant()
        self.membership = await self._get_membership()
        
        if not self.membership or not self._has_fleet_access():
            await self.close(code=4003)
            return
        
        # Verify trip access
        self.trip = await self._get_trip()
        if not self.trip:
            await self.close(code=4004)
            return
        
        # Check branch access
        if self.membership.branch_scope_enabled:
            branch_ids = await self._get_assigned_branch_ids()
            if self.trip.branch_id not in branch_ids:
                await self.close(code=4003)
                return
        
        # Join trip group
        self.trip_group = f"fleet_trip_{self.trip_id}"
        await self.channel_layer.group_add(self.trip_group, self.channel_name)
        
        await self.accept()
        
        # Send initial trip state
        await self._send_initial_state()

    async def disconnect(self, close_code):
        if hasattr(self, 'trip_group'):
            await self.channel_layer.group_discard(self.trip_group, self.channel_name)

    async def receive_json(self, content):
        message_type = content.get("type")
        
        if message_type == "ping":
            await self.send_json({"type": "pong", "timestamp": timezone.now().isoformat()})
        elif message_type == "request_update":
            await self._send_current_state()

    async def trip_update(self, event):
        """Receive trip update from group and send to client."""
        await self.send_json({
            "type": "trip_update",
            "data": event["data"]
        })

    async def location_update(self, event):
        """Receive location update from group and send to client."""
        await self.send_json({
            "type": "location_update",
            "data": event["data"]
        })

    async def stop_update(self, event):
        """Receive stop update from group and send to client."""
        await self.send_json({
            "type": "stop_update",
            "data": event["data"]
        })

    async def _send_initial_state(self):
        """Send initial trip state."""
        state = await self._get_trip_state()
        await self.send_json({
            "type": "initial_state",
            "data": state
        })

    async def _send_current_state(self):
        """Send current trip state."""
        state = await self._get_trip_state()
        await self.send_json({
            "type": "state_update",
            "data": state
        })

    @database_sync_to_async
    def _get_trip(self):
        """Get trip by ID with access check."""
        from .models import FleetTrip
        try:
            return FleetTrip.objects.select_related("vehicle", "driver", "transport_order").get(
                id=self.trip_id, tenant=self.tenant
            )
        except FleetTrip.DoesNotExist:
            return None

    @database_sync_to_async
    def _get_trip_state(self):
        """Get current trip state."""
        from .models import FleetTripLocation, FleetTripStop, FleetTripLocationSample
        
        if not self.trip:
            return None
        
        # Latest location
        latest_location = FleetTripLocation.objects.filter(
            trip=self.trip
        ).order_by("-captured_at").first()
        
        # Stops
        stops = list(FleetTripStop.objects.filter(trip=self.trip).order_by("sequence").values(
            "id", "sequence", "kind", "address", "status", "planned_at", "actual_at"
        ))
        
        # Recent location samples (last 50)
        recent_samples = list(FleetTripLocationSample.objects.filter(
            trip=self.trip
        ).order_by("-captured_at")[:50].values(
            "latitude", "longitude", "speed_kmh", "heading_degrees", "captured_at"
        ))
        
        return {
            "trip": {
                "id": str(self.trip.id),
                "trip_number": self.trip.trip_number,
                "status": self.trip.status,
                "origin": self.trip.origin,
                "destination": self.trip.destination,
                "starts_at": self.trip.starts_at.isoformat() if self.trip.starts_at else None,
                "pickup_at": self.trip.pickup_at.isoformat() if self.trip.pickup_at else None,
                "loaded_at": self.trip.loaded_at.isoformat() if self.trip.loaded_at else None,
                "delivery_at": self.trip.delivery_at.isoformat() if self.trip.delivery_at else None,
            },
            "location": {
                "latitude": float(latest_location.latitude),
                "longitude": float(latest_location.longitude),
                "accuracy_m": float(latest_location.accuracy_m) if latest_location.accuracy_m else None,
                "speed_kmh": float(latest_location.speed_kmh) if latest_location.speed_kmh else None,
                "heading_degrees": float(latest_location.heading_degrees) if latest_location.heading_degrees else None,
                "ignition_on": latest_location.ignition_on,
                "captured_at": latest_location.captured_at.isoformat(),
                "source_provider": latest_location.source_provider,
            } if latest_location else None,
            "stops": stops,
            "recent_path": recent_samples,
        }

    # Reuse authentication methods from FleetLocationConsumer
    _extract_token = FleetLocationConsumer._extract_token
    _authenticate_token = FleetLocationConsumer._authenticate_token
    _get_tenant = FleetLocationConsumer._get_tenant
    _get_membership = FleetLocationConsumer._get_membership
    _has_fleet_access = FleetLocationConsumer._has_fleet_access
    _get_assigned_branch_ids = FleetLocationConsumer._get_assigned_branch_ids


# Background task to broadcast location updates
async def broadcast_location_update(tenant_id, trip_id, location_data):
    """Broadcast location update to WebSocket groups."""
    from channels.layers import get_channel_layer
    
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    
    # Broadcast to trip group
    await channel_layer.group_send(
        f"fleet_trip_{trip_id}",
        {
            "type": "location_update",
            "data": location_data
        }
    )
    
    # Broadcast to tenant location group
    await channel_layer.group_send(
        f"fleet_locations_{tenant_id}",
        {
            "type": "location_update",
            "data": {
                "trip_id": str(trip_id),
                **location_data
            }
        }
    )


# Background task to broadcast trip updates
async def broadcast_trip_update(tenant_id, trip_id, update_data):
    """Broadcast trip update to WebSocket groups."""
    from channels.layers import get_channel_layer
    
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    
    await channel_layer.group_send(
        f"fleet_trip_{trip_id}",
        {
            "type": "trip_update",
            "data": update_data
        }
    )
    
    await channel_layer.group_send(
        f"fleet_locations_{tenant_id}",
        {
            "type": "trip_update",
            "data": {
                "trip_id": str(trip_id),
                **update_data
            }
        }
    )