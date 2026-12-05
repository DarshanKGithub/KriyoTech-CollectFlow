"use client";
import { useLanguage } from "@/components/language-provider";
/**
 * BranchSwitcher — compact navbar dropdown that lets multi-branch users
 * scope the entire app to a specific branch.
 *
 * Renders nothing when the workspace has only one branch or when the branch
 * list cannot be fetched (e.g. offline / insufficient role).
 */

import { useEffect, useRef, useState } from "react";
import ButtonBase from "@mui/material/ButtonBase";
import Divider from "@mui/material/Divider";
import MenuItem from "@mui/material/MenuItem";
import { GitBranch, ChevronDown, Check } from "lucide-react";

import { apiFetch, activeBranchId, setActiveBranchId } from "@/lib/api";
import MenuListPopover from "@mui/material/Menu";
import { UiBox } from "@/components/product-ui";

interface Branch {
  id: string;
  name: string;
  code: string;
  active: boolean;
  is_default: boolean;
}

export function BranchSwitcher() {
  const { t } = useLanguage();
  const [branches, setBranches] = useState<Branch[]>([]);
  const [currentId, setCurrentId] = useState<string>(() => activeBranchId());
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const menuId = "branch-switcher-menu";
  const hasFetched = useRef(false);

  // Load branch list once
  useEffect(() => {
    if (hasFetched.current) return;
    hasFetched.current = true;
    apiFetch("/branches")
      .then((r) =>
        r.ok
          ? (r.json() as Promise<{ branches: Branch[] }>)
          : Promise.resolve({ branches: [] }),
      )
      .then((data) => {
        const list = data.branches ?? [];
        setBranches(list);
        // If stored branch is no longer in the list, reset it
        if (currentId && !list.find((b) => b.id === currentId)) {
          setActiveBranchId("");
          setCurrentId("");
        }
        // Auto-select default branch if nothing is set
        if (!currentId) {
          const def = list.find((b) => b.is_default);
          if (def) {
            setActiveBranchId(def.id);
            setCurrentId(def.id);
          }
        }
      })
      .catch(() => {}); // graceful degradation
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // Sync state when another component calls setActiveBranchId()
  useEffect(() => {
    const handler = (e: Event) => {
      setCurrentId((e as CustomEvent<string>).detail ?? "");
    };
    window.addEventListener("kriyopay:branch-change", handler);
    return () => window.removeEventListener("kriyopay:branch-change", handler);
  }, []);

  // Don't render when there's only one branch (or zero)
  if (branches.length <= 1) return null;

  const current = branches.find((b) => b.id === currentId);
  const label = current ? `${current.code} — ${current.name}` : "All Branches";

  function selectBranch(id: string) {
    setCurrentId(id);
    setActiveBranchId(id);
    setAnchor(null);
  }

  const navbarControl = {
    display: "inline-flex",
    alignItems: "center",
    height: "100%",
    borderRadius: 1.5,
    border: "1px solid transparent",
    cursor: "pointer",
    fontSize: ".875rem",
    fontWeight: 600,
    color: "inherit",
    '&:hover, &[aria-expanded="true"]': {
      bgcolor: "#F0F3EC",
      borderColor: "#DDE5DC",
    },
  } as const;

  return (
    <>
      <ButtonBase
        type="button"
        id={`${menuId}-button`}
        aria-label={t("Switch branch")}
        title={label}
        aria-haspopup="menu"
        aria-expanded={Boolean(anchor)}
        aria-controls={anchor ? menuId : undefined}
        onClick={(e) => setAnchor(e.currentTarget)}
        sx={{
          ...navbarControl,
          gap: 0.75,
          px: 1,
          py: 0.5,
          fontFamily: "inherit",
          minWidth: { xs: 44, sm: 0 },
        }}
      >
        <GitBranch size={15} aria-hidden />
        <UiBox
          component="span"
          sx={{
            display: { xs: "none", sm: "block" },
            maxWidth: 140,
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
          }}
        >
          {label}
        </UiBox>
        <UiBox component="span" sx={{ display: { xs: "none", sm: "flex" } }}>
          <ChevronDown size={13} aria-hidden />
        </UiBox>
      </ButtonBase>

      <MenuListPopover
        anchorEl={anchor}
        open={Boolean(anchor)}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "left" }}
        transformOrigin={{ vertical: "top", horizontal: "left" }}
        slotProps={{
          list: {
            id: menuId,
            "aria-labelledby": `${menuId}-button`,
            sx: { p: 0.75 },
          },
          paper: {
            sx: {
              minWidth: 220,
              maxWidth: 300,
              mt: 0.75,
              border: "1px solid var(--brand-border)",
              borderRadius: 2,
              boxShadow: "0 12px 32px rgba(31, 61, 43, .12)",
            },
          },
        }}
      >
        <UiBox
          sx={{
            px: 1.25,
            py: 0.75,
            fontSize: ".75rem",
            fontWeight: 700,
            color: "#526659",
            textTransform: "uppercase",
            letterSpacing: ".06em",
          }}
        >
          {t("Branch")}
        </UiBox>
        <Divider sx={{ mb: 0.5 }} />

        {/* "All Branches" option — only for unscoped (admin-level) users */}
        <MenuItem
          selected={!currentId}
          onClick={() => selectBranch("")}
          sx={{ borderRadius: 1, fontSize: ".875rem", gap: 1 }}
        >
          <UiBox sx={{ flex: 1 }}>{t("All Branches")}</UiBox>
          {!currentId && <Check size={14} aria-hidden />}
        </MenuItem>

        {branches.map((branch) => (
          <MenuItem
            key={branch.id}
            selected={branch.id === currentId}
            onClick={() => selectBranch(branch.id)}
            sx={{ borderRadius: 1, fontSize: ".875rem", gap: 1 }}
          >
            <UiBox sx={{ flex: 1 }}>
              <UiBox component="strong" sx={{ display: "block" }}>
                {branch.name}
              </UiBox>
              <UiBox
                component="span"
                sx={{ fontSize: ".75rem", color: "#526659" }}
              >
                {branch.code}
              </UiBox>
            </UiBox>
            {branch.id === currentId && <Check size={14} aria-hidden />}
          </MenuItem>
        ))}
      </MenuListPopover>
    </>
  );
}
