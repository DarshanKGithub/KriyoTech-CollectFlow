# Fleet GPS provider adapter

The generic webhook accepts normalized device events at `POST /api/v1/fleet/gps-provider/events`. It is provider-neutral; vendor certification and protocol-specific polling/webhook conversion remain separate integration work.

## Device setup

Workspace owners and fleet operators create/list mappings at `GET|POST /api/v1/fleet/gps-devices`; they can disable a mapping or move it to another same-workspace vehicle with `PATCH /api/v1/fleet/gps-devices/{id}`. Every change requires a reason. The provider/device pair is globally unique in this deployment. Configure a mapping before sending events.

Create body:

```json
{"provider":"ACME_TRACKER","device_id":"truck-901","vehicle_id":"<fleet vehicle UUID>","reason":"Register tracker for pilot vehicle"}
```

## Signed event

Set `FLEET_GPS_WEBHOOK_SECRET` to at least 32 random bytes and provision the same secret only in the provider's secure callback configuration. Requests use the exact raw JSON bytes as the signed body:

```text
X-Fleet-Timestamp: <Unix seconds>
X-Fleet-Signature: <lowercase hex HMAC-SHA256(secret, timestamp + "." + raw body)>
Content-Type: application/json
```

The timestamp may be at most five minutes from server time. Event IDs are namespaced with provider and device for idempotent replay. A device maps to its one currently active trip by vehicle assignment; missing or ambiguous assignment is rejected.

```json
{
  "provider":"ACME_TRACKER",
  "device_id":"truck-901",
  "event_id":"vendor-event-000091",
  "captured_at":"2026-11-01T12:30:00Z",
  "latitude":19.076,
  "longitude":72.8777,
  "accuracy_m":12,
  "speed_kmh":42.5,
  "heading_degrees":87,
  "ignition_on":true
}
```

`accuracy_m`, `speed_kmh`, `heading_degrees`, and `ignition_on` are optional. `ignition_on` must be a JSON boolean and is stored only when the device reports it; phone GPS and missing ignition are not converted into an engine state. Engine-on stationary time is counted only across adjacent fixes that both report ignition on and speed at or below 3 km/h, with each interval capped at two minutes. Accepted timestamps are within the last 24 hours and no more than two minutes ahead. Late samples are retained without moving the latest location backward; only fresh fixes feed live stop/geofence/deviation processing. Signature failures, unknown devices, and bad events are rejected before writes.

## Retention and operations

`fleet.tasks.prune_fleet_location_history` removes expired raw GPS samples and latest-location projections in batches. Celery Beat runs it daily at 02:35 server time. `FLEET_GPS_HISTORY_RETENTION_DAYS` defaults to 90 and accepts 30–3650. The task returns a cutoff, deletion counts, and whether another batch remains. Run repeatedly until `more_pending` is false during a large initial cleanup.

Before pilot activation, configure HTTPS, rotate/provision the webhook secret, confirm provider timestamp/event-ID behavior, replay recorded vendor fixtures, and exercise backup restore plus expiry deletion in staging. The shared-secret generic contract does not replace a provider-specific authorization or certification review.

## Traccar pilot without tracker hardware

Run [Traccar](https://www.traccar.org/quick-start/) alongside the CollectFlow backend. For a local pilot, keep Traccar's web UI and OsmAnd listener on loopback and use the default test database shipped with the portable server. Start the portable distribution from its extracted directory with `java -jar tracker-server.jar conf/traccar.xml`. If both services run directly on the same machine, add these entries to Traccar's `conf/traccar.xml` inside `<properties>`:

```xml
<entry key='web.address'>127.0.0.1</entry>
<entry key='protocols.enable'>osmand</entry>
<entry key='osmand.address'>127.0.0.1</entry>
<entry key='forward.type'>json</entry>
<entry key='forward.url'>http://127.0.0.1:8000/api/v1/fleet/gps-provider/traccar/positions</entry>
<entry key='forward.header'>X-Traccar-Secret: REPLACE_WITH_RANDOM_SECRET</entry>
```

Set the same random value (at least 32 bytes) as `FLEET_TRACCAR_FORWARD_SECRET` in the backend environment. Restart both services after configuring them. Use HTTPS for callbacks outside loopback. The Traccar endpoint authenticates the forwarding server with its own secret and passes accepted fixes to the same fleet GPS pipeline as the signed generic endpoint.

1. Register a device in Traccar with name `CollectFlow Pilot` and identifier `collectflow-pilot-01`.
2. In CollectFlow, map that identifier to a test vehicle using `POST /api/v1/fleet/gps-devices`, `provider` set to `TRACCAR`, and `device_id` set to `collectflow-pilot-01`. Use your workspace's fleet or owner credentials and include a reason.
3. Assign a driver and place exactly one trip for that vehicle in progress. Open **Fleet → Live Tracking**.
4. Send two synthetic [OsmAnd](https://www.traccar.org/osmand/) positions through the Traccar server from PowerShell:

   ```powershell
   Invoke-WebRequest 'http://127.0.0.1:5055/?id=collectflow-pilot-01&lat=19.0760&lon=72.8777&valid=true&speed=12'
   Start-Sleep -Seconds 2
   Invoke-WebRequest 'http://127.0.0.1:5055/?id=collectflow-pilot-01&lat=19.0772&lon=72.8790&valid=true&speed=15'
   ```

   The marker should show the second point within one refresh cycle, and trip history should contain both. Coordinates age out of the live status after two minutes, so send a fresh point if the map shows the vehicle as stale.

When hardware arrives, enable the [protocol and port for its model](https://www.traccar.org/devices/), register the identifier it reports (typically its IMEI), and map that identifier to the same CollectFlow vehicle. Disable the simulated mapping and send a real fix during an active trip to verify the replacement.

### Basemap used by CollectFlow and Traccar

CollectFlow's Live Tracking, route playback, and geofence editor share one basemap. By default it matches Traccar's built-in [OpenStreetMap layer](https://www.traccar.org/map-layers/) (`osm`). Select OpenStreetMap as the default in Traccar's server preferences. To use a different XYZ provider in both apps, set the tile template and attribution with the `NEXT_PUBLIC_MAP_TILE_*` variables in the CollectFlow frontend build and configure the same template as Traccar's custom layer.
