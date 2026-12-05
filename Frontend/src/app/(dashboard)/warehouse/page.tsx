import { WorkspaceRegister } from "@/components/workspace-register";

export default function WarehousePage() {
  return (
    <WorkspaceRegister
      title="Warehouse"
      description="Review stock availability, items, and storage locations."
      registers={[
        {
          name: "Stock balances",
          endpoint: "/warehouse/balances",
          columns: [
            ["stock_item__code", "Item code"],
            ["stock_item__name", "Item"],
            ["location__name", "Location"],
            ["quantity_on_hand", "On hand"],
            ["quantity_allocated", "Allocated"],
            ["quantity_available", "Available"],
          ],
        },
        {
          name: "Items",
          endpoint: "/warehouse/items",
          columns: [
            ["code", "Code"],
            ["name", "Item"],
            ["category", "Category"],
            ["is_active", "Status"],
          ],
        },
        {
          name: "Locations",
          endpoint: "/warehouse/locations",
          columns: [
            ["code", "Code"],
            ["name", "Location"],
            ["location_type", "Type"],
            ["is_active", "Status"],
          ],
        },
      ]}
    />
  );
}
