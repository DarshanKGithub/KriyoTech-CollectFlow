import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GeofenceMapEditor } from "@/app/(dashboard)/fleet/geofences/geofence-map-editor";
import { MAP_TILE_SIZE, useMapViewport } from "./use-map-viewport";

function TestMap({ longitude }: { longitude: number }) {
  const { viewport, origin, zoom, interactions, resetView } = useMapViewport(
    0,
    longitude,
    12,
    { width: 400, height: 300 },
  );
  return (
    <>
      <div
        ref={viewport}
        data-testid="viewport"
        data-center-x={origin.x}
        data-zoom={zoom}
        {...interactions}
      />
      <button onClick={resetView}>Reset</button>
    </>
  );
}

beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue(
    new DOMRect(0, 0, 400, 300),
  );
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("map viewport", () => {
  it("zooms towards the cursor and keeps the view when the GPS position updates", () => {
    const { rerender } = render(<TestMap longitude={0} />);
    const viewport = screen.getByTestId("viewport");
    const cursorOffset = 100;
    const worldAtCursor = () =>
      (Number(viewport.dataset.centerX) + cursorOffset / MAP_TILE_SIZE) /
      2 ** Number(viewport.dataset.zoom);
    const beforeZoom = worldAtCursor();

    const wheel = new WheelEvent("wheel", {
      bubbles: true,
      cancelable: true,
      deltaY: -100,
      clientX: 300,
      clientY: 150,
    });
    fireEvent(viewport, wheel);
    expect(wheel.defaultPrevented).toBe(true);
    expect(viewport.dataset.zoom).toBe("13");
    expect(worldAtCursor()).toBeCloseTo(beforeZoom, 12);

    const wheelOut = new WheelEvent("wheel", {
      bubbles: true,
      cancelable: true,
      deltaY: 100,
      clientX: 300,
      clientY: 150,
    });
    Object.defineProperty(wheelOut, "timeStamp", {
      value: wheel.timeStamp + 100,
    });
    fireEvent(viewport, wheelOut);
    expect(viewport.dataset.zoom).toBe("12");
    expect(worldAtCursor()).toBeCloseTo(beforeZoom, 12);

    rerender(<TestMap longitude={20} />);
    expect(worldAtCursor()).toBeCloseTo(beforeZoom, 12);
    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(viewport.dataset.zoom).toBe("12");
    expect(Number(viewport.dataset.centerX) / 2 ** 12).toBeCloseTo(
      200 / 360,
      12,
    );
  });

  it("pans a geofence without adding a vertex and still accepts the next click", () => {
    const addPoint = vi.fn();
    render(
      <GeofenceMapEditor
        shape="POLYGON"
        center={null}
        radiusM={100}
        points={[]}
        onPickCenter={vi.fn()}
        onAddPoint={addPoint}
        onUndoPoint={vi.fn()}
      />,
    );
    const viewport = screen.getByLabelText("Map viewport");
    const capture = vi.fn();
    Object.defineProperty(viewport, "setPointerCapture", { value: capture });

    const sendPointer = (type: string, clientX: number) => {
      const event = new MouseEvent(type, {
        bubbles: true,
        button: 0,
        clientX,
        clientY: 150,
      });
      Object.defineProperties(event, {
        isPrimary: { value: true },
        pointerId: { value: 1 },
      });
      fireEvent(viewport, event);
    };

    sendPointer("pointerdown", 200);
    sendPointer("pointermove", 260);
    sendPointer("pointerup", 260);
    fireEvent.click(viewport, { detail: 1, clientX: 260, clientY: 150 });
    expect(capture).toHaveBeenCalledWith(1);
    expect(addPoint).not.toHaveBeenCalled();
    expect(
      screen.getByRole("button", { name: "Reset map view" }),
    ).toBeDefined();

    sendPointer("pointerdown", 200);
    sendPointer("pointerup", 200);
    fireEvent.click(viewport, { detail: 1, clientX: 200, clientY: 150 });
    expect(addPoint).toHaveBeenCalledTimes(1);
    expect(addPoint.mock.calls[0][0]).toBeLessThan(73.8567);
  });
});
