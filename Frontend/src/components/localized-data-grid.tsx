"use client";

import { useMemo } from "react";
import {
  DataGrid,
  type DataGridProps,
  type GridValidRowModel,
} from "@mui/x-data-grid";
import { enUS } from "@mui/x-data-grid/locales";
import { useLanguage } from "@/components/language-provider";

const defaultText = enUS.components.MuiDataGrid.defaultProps.localeText;

export function LocalizedDataGrid<Row extends GridValidRowModel>({
  localeText,
  ...props
}: DataGridProps<Row>) {
  const { language, locale, t } = useLanguage();
  const gridText = useMemo<DataGridProps<Row>["localeText"]>(() => {
    if (language === "en") return localeText;

    const number = new Intl.NumberFormat(locale);
    const activeFilters = (count: number) =>
      t(count === 1 ? "{value1} active filter" : "{value1} active filters", {
        value1: number.format(count),
      });
    return {
      ...Object.fromEntries(
        Object.entries(defaultText)
          .filter(([, value]) => typeof value === "string")
          .map(([key, value]) => [key, t(value as string)]),
      ),
      toolbarFiltersTooltipActive: activeFilters,
      columnHeaderFiltersTooltipActive: activeFilters,
      footerRowSelected: (count) =>
        t(count === 1 ? "{value1} row selected" : "{value1} rows selected", {
          value1: number.format(count),
        }),
      paginationDisplayedRows: ({ from, to, count, estimated }) =>
        t("{value1}–{value2} of {value3}", {
          value1: number.format(from),
          value2: number.format(to),
          value3:
            count >= 0
              ? number.format(count)
              : estimated && estimated > to
                ? t("around {value1}", { value1: number.format(estimated) })
                : t("more than {value1}", { value1: number.format(to) }),
        }),
      paginationItemAriaLabel: (type) => {
        const labels = {
          first: "Go to first page",
          last: "Go to last page",
          next: "Go to next page",
          previous: "Go to previous page",
        };
        return t(labels[type]);
      },
      ...localeText,
    };
  }, [language, locale, localeText, t]);

  return <DataGrid {...props} localeText={gridText} />;
}
