import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { apiFetch } from "@/lib/api";
import TripFollowUpsPage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("leaves the follow-up open when the resolve dialog is cancelled and updates the queue after confirmation", async () => {
  const item = {
    id: "follow-up-1",
    category: "MISSING_RECEIPT",
    description: "Collect the signed receipt.",
    trip_number: "TR-1042",
    due_at: null,
    status: "OPEN",
    resolution_note: "",
  };
  vi.mocked(apiFetch).mockImplementation(async (_, options) =>
    options?.method === "PATCH"
      ? Response.json({ ...item, status: "RESOLVED" })
      : Response.json([item]),
  );

  render(
    <WorkspaceAccessContext.Provider
      value={{
        role: "OWNER",
        entitlements: { features: { fleet_management: { enabled: true } } },
      }}
    >
      <TripFollowUpsPage />
    </WorkspaceAccessContext.Provider>,
  );
  fireEvent.click(await screen.findByRole("button", { name: "Mark resolved" }));
  fireEvent.click(
    within(
      await screen.findByRole("dialog", { name: "Resolve follow-up" }),
    ).getByRole("button", { name: "Cancel" }),
  );
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(vi.mocked(apiFetch).mock.calls).toHaveLength(1);

  fireEvent.click(screen.getByRole("button", { name: "Mark resolved" }));
  const dialog = within(
    await screen.findByRole("dialog", { name: "Resolve follow-up" }),
  );
  fireEvent.click(dialog.getByRole("button", { name: "Mark resolved" }));
  expect(await screen.findByText("Follow-up resolved.")).toBeTruthy();
  expect(
    screen.queryByText("Collect the signed receipt.", { selector: "li *" }),
  ).toBeNull();
  expect(apiFetch).toHaveBeenLastCalledWith("/fleet/follow-ups/follow-up-1", {
    method: "PATCH",
    body: JSON.stringify({ action: "resolve", note: "" }),
  });
});
