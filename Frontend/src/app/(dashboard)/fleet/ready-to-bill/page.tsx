"use client";
import { useLanguage } from "@/components/language-provider";

import { Box, Button, Typography } from "@mui/material";
import { ArrowRight, FileText } from "lucide-react";
import Link from "next/link";
import { ReadyToBillQueue } from "@/components/ready-to-bill-queue";

export default function ReadyToBillPage() {
  const { t } = useLanguage();
  return (
    <Box
      component="main"
      sx={{
        minWidth: 0,
        flex: 1,
        display: "flex",
        flexDirection: "column",
        gap: { xs: 1.5, sm: 2 },
        px: { xs: 1.5, sm: 2.5, lg: 3 },
        py: { xs: 1.5, sm: 2.5 },
        bgcolor: "#FAF9F5",
        color: "#20372B",
      }}
    >
      <Box
        component="header"
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 1.5,
          minHeight: { sm: 110 },
          borderRadius: 2.5,
          px: { xs: 2, sm: 3 },
          py: { xs: 2, sm: 2.5 },
          color: "#FFFFFF",
          background:
            "radial-gradient(ellipse at 92% 0%, #356147, transparent 61%), linear-gradient(110deg, #193B2B, #234A37)",
        }}
      >
        <Box>
          <Typography
            component="h1"
            sx={{
              fontSize: { xs: "1.5rem", sm: "2rem" },
              fontWeight: 750,
              letterSpacing: "-.035em",
              lineHeight: 1.15,
            }}
          >
            {t("Ready to Bill")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Resolve billing holds on delivered trips and review the resulting invoice drafts.",
            )}
          </Typography>
        </Box>
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
          <Button
            component={Link}
            href="/fleet/ar-automation#contracts"
            variant="outlined"
            startIcon={<FileText size={16} aria-hidden />}
            sx={{
              color: "#FFFFFF",
              borderColor: "#86A592",
              "&:hover": { bgcolor: "#FFFFFF18" },
            }}
          >
            {t("Contracts & rates")}
          </Button>
          <Button
            component={Link}
            href="/fleet/customer-invoices"
            variant="contained"
            disableElevation
            endIcon={<ArrowRight size={16} aria-hidden />}
            sx={{
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#FFFFFF" },
            }}
          >
            {t("Customer invoices")}
          </Button>
        </Box>
      </Box>
      <ReadyToBillQueue />
    </Box>
  );
}
