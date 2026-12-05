"use client";

import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type MouseEvent,
  type PointerEvent,
} from "react";

export const MAP_TILE_SIZE = 256;
const MAX_LATITUDE = 85.05112878;
const MIN_ZOOM = 3;
const MAX_ZOOM = 18;

type Point = { x: number; y: number };
type MapView = Point & { zoom: number };
type ViewportSize = { width: number; height: number };

export function worldPoint(
  latitude: number,
  longitude: number,
  zoom: number,
): Point {
  const scale = 2 ** zoom;
  const lat = Math.max(-MAX_LATITUDE, Math.min(MAX_LATITUDE, latitude));
  const sin = Math.sin((lat * Math.PI) / 180);
  return {
    x: ((longitude + 180) / 360) * scale,
    y: (0.5 - Math.log((1 + sin) / (1 - sin)) / (4 * Math.PI)) * scale,
  };
}

export function nearestWorldX(x: number, centerX: number, scale: number) {
  return x + Math.round((centerX - x) / scale) * scale;
}

export function geographicPoint(
  x: number,
  y: number,
  zoom: number,
): [number, number] {
  const scale = 2 ** zoom;
  const longitude = (nearestWorldX(x, scale / 2, scale) / scale) * 360 - 180;
  const latitude =
    (Math.atan(Math.sinh(Math.PI * (1 - (2 * clamp(y, 0, scale)) / scale))) *
      180) /
    Math.PI;
  return [longitude, latitude];
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

function moveView(view: MapView, dx: number, dy: number): MapView {
  const worldPixels = MAP_TILE_SIZE * 2 ** view.zoom;
  return {
    x: nearestWorldX(view.x + dx / worldPixels, 0.5, 1),
    y: clamp(view.y + dy / worldPixels, 0, 1),
    zoom: view.zoom,
  };
}

export function useMapViewport(
  latitude: number,
  longitude: number,
  defaultZoom: number | ((size: ViewportSize) => number),
  initialSize: ViewportSize,
  enabled = true,
) {
  const viewport = useRef<HTMLDivElement>(null);
  const [manualView, setManualView] = useState<MapView | null>(null);
  const [size, setSize] = useState(initialSize);
  const drag = useRef<{
    id: number;
    start: Point;
    view: MapView;
    moved: boolean;
  } | null>(null);
  const suppressClick = useRef(false);
  const fittedZoom =
    typeof defaultZoom === "function" ? defaultZoom(size) : defaultZoom;
  const automaticView = useMemo(
    () => ({ ...worldPoint(latitude, longitude, 0), zoom: fittedZoom }),
    [latitude, longitude, fittedZoom],
  );
  const view = manualView ?? automaticView;
  const zoom = view.zoom;
  const origin = useMemo(
    () => ({ x: view.x * 2 ** zoom, y: view.y * 2 ** zoom }),
    [view.x, view.y, zoom],
  );

  useEffect(() => {
    const element = viewport.current;
    if (!enabled || !element) return;
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      if (width && height) setSize({ width, height });
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [enabled]);

  useEffect(() => {
    const element = viewport.current;
    if (!enabled || !element) return;
    let lastWheelStep = -Infinity;
    const onWheel = (event: WheelEvent) => {
      if (!event.deltaY || Math.abs(event.deltaX) > Math.abs(event.deltaY))
        return;
      event.preventDefault();
      if (drag.current?.moved || event.timeStamp - lastWheelStep < 80) return;
      lastWheelStep = event.timeStamp;
      const rect = element.getBoundingClientRect();
      const dx = event.clientX - rect.left - rect.width / 2;
      const dy = event.clientY - rect.top - rect.height / 2;
      const direction = event.deltaY < 0 ? 1 : -1;
      setManualView((previous) => {
        const current = previous ?? automaticView;
        const nextZoom = clamp(current.zoom + direction, MIN_ZOOM, MAX_ZOOM);
        if (nextZoom === current.zoom) return previous;
        const offset = 2 ** direction - 1;
        return moveView(
          { ...current, zoom: nextZoom },
          dx * offset,
          dy * offset,
        );
      });
    };
    element.addEventListener("wheel", onWheel, { passive: false });
    return () => element.removeEventListener("wheel", onWheel);
  }, [automaticView, enabled]);

  function zoomBy(amount: number) {
    setManualView((previous) => {
      const current = previous ?? automaticView;
      const nextZoom = clamp(current.zoom + amount, MIN_ZOOM, MAX_ZOOM);
      if (nextZoom === current.zoom) return previous;
      return { ...current, zoom: nextZoom };
    });
  }

  function onPointerDown(event: PointerEvent<HTMLDivElement>) {
    if (event.button !== 0 || !event.isPrimary) return;
    suppressClick.current = false;
    if ((event.target as Element).closest("button, a")) return;
    drag.current = {
      id: event.pointerId,
      start: { x: event.clientX, y: event.clientY },
      view,
      moved: false,
    };
  }

  function onPointerMove(event: PointerEvent<HTMLDivElement>) {
    const active = drag.current;
    if (!active || active.id !== event.pointerId) return;
    const dx = event.clientX - active.start.x;
    const dy = event.clientY - active.start.y;
    if (!active.moved) {
      if (Math.hypot(dx, dy) < 4) return;
      event.currentTarget.setPointerCapture(event.pointerId);
      active.moved = true;
    }
    setManualView(moveView(active.view, -dx, -dy));
  }

  function endDrag(event: PointerEvent<HTMLDivElement>) {
    const active = drag.current;
    if (!active || active.id !== event.pointerId) return;
    suppressClick.current = active.moved;
    drag.current = null;
  }

  function onClickCapture(event: MouseEvent<HTMLDivElement>) {
    if (!suppressClick.current || event.detail === 0) return;
    suppressClick.current = false;
    event.stopPropagation();
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (
      event.target !== event.currentTarget ||
      event.altKey ||
      event.ctrlKey ||
      event.metaKey
    )
      return;
    const pan: Record<string, [number, number]> = {
      ArrowLeft: [-80, 0],
      ArrowRight: [80, 0],
      ArrowUp: [0, -80],
      ArrowDown: [0, 80],
    };
    const offset = pan[event.key];
    if (offset)
      setManualView((previous) =>
        moveView(previous ?? automaticView, ...offset),
      );
    else if (event.key === "+" || event.key === "=") zoomBy(1);
    else if (event.key === "-") zoomBy(-1);
    else return;
    event.preventDefault();
  }

  return {
    viewport,
    origin,
    size,
    zoom,
    zoomBy,
    canZoomIn: zoom < MAX_ZOOM,
    canZoomOut: zoom > MIN_ZOOM,
    isAdjusted: manualView !== null,
    resetView: () => setManualView(null),
    interactions: {
      tabIndex: 0,
      onPointerDown,
      onPointerMove,
      onPointerUp: endDrag,
      onPointerCancel: endDrag,
      onLostPointerCapture: endDrag,
      onPointerLeave: (event: PointerEvent<HTMLDivElement>) => {
        if (!drag.current?.moved) endDrag(event);
      },
      onClickCapture,
      onKeyDown,
    },
  };
}
