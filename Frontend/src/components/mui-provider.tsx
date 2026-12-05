"use client";
import { useMemo } from "react";
import { financeTokens } from "@/lib/finance-design";
import { brandColors } from "@/lib/brand-colors";
import { usePartnerBrand } from "@/components/partner-brand";
import { useLanguage } from "@/components/language-provider";

import { createTheme, ThemeProvider } from "@mui/material/styles";
import CssBaseline from "@mui/material/CssBaseline";
import { LocalizationProvider } from "@mui/x-date-pickers/LocalizationProvider";
import { AdapterDayjs } from "@mui/x-date-pickers/AdapterDayjs";
import { enUS } from "@mui/x-date-pickers/locales";
import "dayjs/locale/hi";
import "dayjs/locale/mr";

const pickerText =
  enUS.components.MuiLocalizationProvider.defaultProps.localeText;

export const productTheme = createTheme({
  breakpoints: { values: { xs: 0, sm: 640, md: 768, lg: 1024, xl: 1280 } },
  palette: {
    primary: {
      main: brandColors.green,
      light: brandColors.greenScale[500],
      dark: brandColors.greenScale[800],
      contrastText: "#FFFFFF",
    },
    secondary: {
      main: "#EDF3EE",
      light: brandColors.canvas,
      dark: "#DCE5E0",
      contrastText: brandColors.green,
    },
    success: { main: financeTokens.success },
    warning: { main: financeTokens.warning },
    error: { main: financeTokens.error },
    info: { main: financeTokens.info },
    background: {
      default: financeTokens.background,
      paper: financeTokens.surface,
    },
    text: { primary: financeTokens.ink, secondary: financeTokens.muted },
    divider: financeTokens.border,
    action: {
      hover: "rgba(0,0,0,.04)",
      selected: "rgba(0,0,0,.08)",
      focus: "rgba(0,0,0,.12)",
    },
  },
  typography: {
    fontFamily: "Arial, Helvetica, sans-serif",
    h4: { fontSize: 28, fontWeight: 700, letterSpacing: "-0.025em" },
    h6: { fontSize: 18, fontWeight: 700 },
    subtitle1: { fontSize: 15, fontWeight: 600 },
    subtitle2: { fontSize: 13, fontWeight: 600 },
    body1: { fontSize: 14 },
    body2: { fontSize: 13, lineHeight: 1.6 },
    button: { textTransform: "none", fontWeight: 600, fontSize: 13 },
  },
  shape: { borderRadius: financeTokens.radius },
  components: {
    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: {
        root: ({ theme }) => ({
          minHeight: financeTokens.controlHeight,
          gap: 6,
          "&.Mui-focusVisible": {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: 2,
          },
        }),
      },
    },
    MuiCssBaseline: {
      styleOverrides: {
        "@media (prefers-reduced-motion: reduce)": {
          "*, *::before, *::after": {
            animationDuration: "0.01ms !important",
            transitionDuration: "0.01ms !important",
          },
        },
      },
    },
    MuiTextField: { defaultProps: { size: "small", variant: "outlined" } },
    MuiInputBase: {
      styleOverrides: { root: { fontSize: 13 }, input: { minWidth: 0 } },
    },
    MuiPaper: {
      styleOverrides: { outlined: { borderColor: financeTokens.border } },
    },
    MuiDrawer: {
      styleOverrides: {
        paper: { backgroundColor: "#FFFFFF", borderColor: brandColors.border },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          backgroundColor: brandColors.surface,
          "& .MuiOutlinedInput-notchedOutline": {
            borderColor: brandColors.border,
          },
        },
      },
    },
    MuiTableCell: {
      styleOverrides: {
        root: { fontSize: 12, borderColor: brandColors.border },
        head: { fontWeight: 700, background: brandColors.subtle },
      },
    },
    MuiDialog: { styleOverrides: { paper: { borderRadius: 16 } } },
    MuiLink: { defaultProps: { underline: "hover" } },
  },
});

export function MuiProvider({ children }: { children: React.ReactNode }) {
  const { primary_color } = usePartnerBrand();
  const { language, t } = useLanguage();
  const theme = useMemo(
    () =>
      createTheme(productTheme, {
        palette: { primary: { main: primary_color } },
      }),
    [primary_color],
  );
  const dateText = useMemo(
    () =>
      language === "en"
        ? undefined
        : Object.fromEntries(
            Object.entries(pickerText)
              .filter(([, value]) => typeof value === "string")
              .map(([key, value]) => [key, t(value as string)]),
          ),
    [language, t],
  );

  return (
    <ThemeProvider theme={theme}>
      <LocalizationProvider
        dateAdapter={AdapterDayjs}
        adapterLocale={language}
        localeText={dateText}
      >
        <CssBaseline />
        {children}
      </LocalizationProvider>
    </ThemeProvider>
  );
}
