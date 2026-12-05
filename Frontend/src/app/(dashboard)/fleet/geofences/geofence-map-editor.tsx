"use client";
import { useLanguage } from "@/components/language-provider";

/* eslint-disable @next/next/no-img-element */

import { useMemo } from "react";
import { mapAttribution, mapTileUrl } from "@/lib/map-basemap";
import {
  MAP_TILE_SIZE as TILE,
  geographicPoint,
  nearestWorldX,
  useMapViewport,
  worldPoint,
} from "@/lib/use-map-viewport";
import { Minus, MousePointer2, Plus, Undo2 } from "lucide-react";

const DEFAULT_CENTER = { latitude: 18.5204, longitude: 73.8567 };

export function GeofenceMapEditor({
  shape,
  center,
  radiusM,
  points,
  onPickCenter,
  onAddPoint,
  onUndoPoint,
}: {
  shape: "CIRCLE" | "POLYGON";
  center: { latitude: number; longitude: number } | null;
  radiusM: number;
  points: [number, number][];
  onPickCenter: (latitude: number, longitude: number) => void;
  onAddPoint: (longitude: number, latitude: number) => void;
  onUndoPoint: () => void;
}) {
  const { t } = useLanguage();
  const mapCenter = useMemo(() => {
    if (center) return center;
    if (shape === "POLYGON" && points.length) {
      return {
        longitude:
          points.reduce((sum, point) => sum + point[0], 0) / points.length,
        latitude:
          points.reduce((sum, point) => sum + point[1], 0) / points.length,
      };
    }
    return DEFAULT_CENTER;
  }, [center, points, shape]);
  const {
    viewport,
    origin,
    size,
    zoom,
    zoomBy,
    canZoomIn,
    canZoomOut,
    isAdjusted,
    resetView,
    interactions,
  } = useMapViewport(mapCenter.latitude, mapCenter.longitude, 13, {
    width: 840,
    height: 340,
  });

  const map = useMemo(() => {
    const columns = Math.ceil(size.width / TILE) + 2;
    const rows = Math.ceil(size.height / TILE) + 2;
    const firstX = Math.floor(origin.x - size.width / (2 * TILE));
    const firstY = Math.floor(origin.y - size.height / (2 * TILE));
    const scale = 2 ** zoom;
    const tiles = [];
    for (let row = 0; row < rows; row++)
      for (let column = 0; column < columns; column++) {
        const x = firstX + column,
          y = firstY + row;
        if (y < 0 || y >= scale) continue;
        const wrappedX = ((x % scale) + scale) % scale;
        tiles.push({
          key: `${zoom}/${x}/${y}`,
          src: mapTileUrl(zoom, wrappedX, y),
          left: (x - origin.x) * TILE + size.width / 2,
          top: (y - origin.y) * TILE + size.height / 2,
        });
      }
    const project = (longitude: number, latitude: number) => {
      const point = worldPoint(latitude, longitude, zoom);
      const x = nearestWorldX(point.x, origin.x, scale);
      return [
        (x - origin.x) * TILE + size.width / 2,
        (point.y - origin.y) * TILE + size.height / 2,
      ] as const;
    };
    const projectedPoints = points.map(([longitude, latitude]) =>
      project(longitude, latitude),
    );
    const selectedCenter = center
      ? project(center.longitude, center.latitude)
      : null;
    const radiusPixels = center
      ? (radiusM * TILE * scale) /
        (2 *
          Math.PI *
          6_371_008.8 *
          Math.max(0.01, Math.cos((center.latitude * Math.PI) / 180)))
      : 0;
    return { tiles, projectedPoints, selectedCenter, radiusPixels };
  }, [center, origin, points, radiusM, size, zoom]);

  function handleMapClick(event: React.MouseEvent<HTMLDivElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    const [longitude, latitude] = geographicPoint(
      origin.x + (event.clientX - rect.left - rect.width / 2) / TILE,
      origin.y + (event.clientY - rect.top - rect.height / 2) / TILE,
      zoom,
    );
    if (shape === "CIRCLE") onPickCenter(latitude, longitude);
    else onAddPoint(longitude, latitude);
  }

  return (
    <section
      className="overflow-hidden rounded-xl border border-line bg-white"
      aria-label={t("Geofence map editor")}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-[#f4f7f1] px-3 py-2.5">
        <div className="flex items-center gap-2 text-sm font-semibold text-[#214735]">
          <MousePointer2 size={15} aria-hidden="true" />
          {shape === "CIRCLE"
            ? t("Place the site centre on the map")
            : t("Add polygon points on the map")}
        </div>
        <div className="flex items-center gap-2">
          {shape === "POLYGON" && (
            <span className="mr-1 text-[11px] text-slate-500">
              {points.length}
              {t(" point")}
              {points.length === 1 ? "" : t("s")}
              {t(" · need 3+")}
            </span>
          )}
          {isAdjusted && (
            <button
              type="button"
              onClick={resetView}
              className="rounded-lg border border-line bg-white px-2 py-1 text-xs font-semibold text-forest"
            >
              {t("Reset map view")}
            </button>
          )}
          <button
            type="button"
            aria-label={t("Zoom out")}
            onClick={() => zoomBy(-1)}
            disabled={!canZoomOut}
            className="grid size-8 place-items-center rounded-lg border border-line bg-white text-forest hover:bg-[#e5efe6] disabled:opacity-40"
          >
            <Minus size={15} />
          </button>
          <span className="w-9 text-center text-xs tabular-nums text-[#53685c]">
            {zoom}×
          </span>
          <button
            type="button"
            aria-label={t("Zoom in")}
            onClick={() => zoomBy(1)}
            disabled={!canZoomIn}
            className="grid size-8 place-items-center rounded-lg border border-line bg-white text-forest hover:bg-[#e5efe6] disabled:opacity-40"
          >
            <Plus size={15} />
          </button>
        </div>
      </div>
      <div
        ref={viewport}
        {...interactions}
        onClick={handleMapClick}
        aria-label={t("Map viewport")}
        className="relative h-[clamp(300px,48dvh,530px)] touch-none cursor-grab select-none overflow-hidden bg-[#e9eeeb] focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-forest active:cursor-grabbing"
      >
        {map.tiles.map((tile) => (
          <img
            key={tile.key}
            src={tile.src}
            alt=""
            aria-hidden="true"
            draggable={false}
            className="pointer-events-none absolute max-w-none select-none"
            style={{
              left: tile.left,
              top: tile.top,
              width: TILE,
              height: TILE,
            }}
          />
        ))}
        <svg
          className="pointer-events-none absolute inset-0 size-full overflow-visible"
          aria-hidden="true"
        >
          {shape === "POLYGON" && map.projectedPoints.length > 0 && (
            <>
              {map.projectedPoints.length >= 3 && (
                <polygon
                  points={map.projectedPoints
                    .map(([x, y]) => `${x},${y}`)
                    .join(" ")}
                  fill="rgba(22, 115, 74, .14)"
                  stroke="#16734A"
                  strokeWidth="2.5"
                />
              )}
              {map.projectedPoints.length > 1 && (
                <polyline
                  points={map.projectedPoints
                    .map(([x, y]) => `${x},${y}`)
                    .join(" ")}
                  fill="none"
                  stroke="#16734A"
                  strokeWidth="2.5"
                  strokeDasharray="6 4"
                />
              )}
              {map.projectedPoints.map(([x, y], index) => (
                <circle
                  key={index}
                  cx={x}
                  cy={y}
                  r="5"
                  fill="#fff"
                  stroke="#16734A"
                  strokeWidth="2.5"
                />
              ))}
            </>
          )}
          {shape === "CIRCLE" && map.selectedCenter && (
            <>
              <circle
                cx={map.selectedCenter[0]}
                cy={map.selectedCenter[1]}
                r={Math.max(3, map.radiusPixels)}
                fill="rgba(22, 115, 74, .14)"
                stroke="#16734A"
                strokeWidth="2.5"
              />
              <circle
                cx={map.selectedCenter[0]}
                cy={map.selectedCenter[1]}
                r="5"
                fill="#fff"
                stroke="#16734A"
                strokeWidth="2.5"
              />
            </>
          )}
        </svg>
        <a
          href={mapAttribution.url}
          target="_blank"
          rel="noreferrer"
          onClick={(event) => event.stopPropagation()}
          className="absolute bottom-2 right-2 rounded bg-white/90 px-2 py-1 text-[10px] text-slate-700 shadow"
        >
          {mapAttribution.text}
        </a>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line bg-[#f6f8f3] px-3 py-2 text-xs text-[#53685c]">
        <span>
          {shape === "CIRCLE" && center
            ? t("{value1}, {value2} · {value3} m radius", {
                value1: String(center.latitude.toFixed(5)),
                value2: String(center.longitude.toFixed(5)),
                value3: String(radiusM),
              })
            : t("Review the outline before saving.")}
        </span>
        {shape === "POLYGON" && points.length > 0 && (
          <button
            type="button"
            onClick={onUndoPoint}
            className="inline-flex items-center gap-1 font-semibold text-forest"
          >
            <Undo2 size={12} />
            {t("Undo last point")}
          </button>
        )}
      </div>
      <p className="px-3 py-1.5 text-xs text-[#53685c]">
        {t("Map tiles are loaded from the configured provider.")}
      </p>
    </section>
  );
}
