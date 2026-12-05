"use client";
import { useLanguage } from "@/components/language-provider";

import Box from "@mui/material/Box";
import TextField from "@mui/material/TextField";
import type { GridDensity } from "@mui/x-data-grid";

export function GridDensityControl({
  value,
  onChange,
}: {
  value: GridDensity;
  onChange: (value: GridDensity) => void;
}) {
  const { t } = useLanguage();
  return (
    <Box sx={{ display: "flex", justifyContent: "flex-end", p: 1 }}>
      <TextField
        select
        label={t("Row spacing")}
        value={value}
        onChange={(event) => onChange(event.target.value as GridDensity)}
        size="small"
        slotProps={{
          select: { native: true },
          htmlInput: { "aria-label": "Row spacing" },
        }}
        sx={{ minWidth: 145 }}
      >
        <option value="compact">{t("Compact")}</option>
        <option value="standard">{t("Standard")}</option>
        <option value="comfortable">{t("Comfortable")}</option>
      </TextField>
    </Box>
  );
}
