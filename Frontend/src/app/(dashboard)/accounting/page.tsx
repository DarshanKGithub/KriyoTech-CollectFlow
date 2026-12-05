import { WorkspaceRegister } from "@/components/workspace-register";

export default function AccountingPage() {
  return (
    <WorkspaceRegister
      title="Accounting"
      description="Review your chart of accounts and journal entries."
      registers={[
        {
          name: "Chart of accounts",
          endpoint: "/accounting/accounts",
          columns: [
            ["code", "Code"],
            ["name", "Account"],
            ["account_type", "Type"],
            ["normal_balance", "Normal balance"],
            ["is_active", "Status"],
          ],
        },
        {
          name: "Journal entries",
          endpoint: "/accounting/journal",
          columns: [
            ["entry_number", "Entry"],
            ["date", "Date"],
            ["description", "Description"],
            ["status", "Status"],
            ["total_debit", "Debit"],
            ["total_credit", "Credit"],
          ],
        },
      ]}
    />
  );
}
