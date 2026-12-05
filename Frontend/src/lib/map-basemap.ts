// The default matches Traccar's built-in OpenStreetMap layer (`osm`).
const tileTemplate =
  process.env.NEXT_PUBLIC_MAP_TILE_URL_TEMPLATE ||
  "https://tile.openstreetmap.org/{z}/{x}/{y}.png";

export const mapAttribution = {
  text:
    process.env.NEXT_PUBLIC_MAP_TILE_ATTRIBUTION ||
    "© OpenStreetMap contributors",
  url:
    process.env.NEXT_PUBLIC_MAP_TILE_ATTRIBUTION_URL ||
    "https://www.openstreetmap.org/copyright",
};

export function mapTileUrl(zoom: number, x: number, y: number): string {
  return tileTemplate
    .replaceAll("{z}", String(zoom))
    .replaceAll("{x}", String(x))
    .replaceAll("{y}", String(y));
}
