"use client";
import { useState, useEffect, useCallback } from "react";
import { apiFetch } from "@/lib/api";

export interface Branch {
  id: string;
  name: string;
  code: string;
  active: boolean;
  is_default: boolean;
}

export function useBranchFilter() {
  const [branches, setBranches] = useState<Branch[]>([]);
  const [selectedBranchId, setSelectedBranchId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadBranches = useCallback(async () => {
    try {
      const response = await apiFetch("/branches");
      if (response.ok) {
        const data = await response.json();
        const branchList: Branch[] = Array.isArray(data.branches)
          ? data.branches
          : [];
        setBranches(branchList);

        // Auto-select default branch if nothing is set
        if (!selectedBranchId && branchList.length > 0) {
          const defaultBranch =
            branchList.find((b: Branch) => b.is_default) || branchList[0];
          setSelectedBranchId(defaultBranch.id);
        }
      } else {
        setError("Failed to load branches");
      }
    } catch {
      setError("Failed to load branches");
    } finally {
      setLoading(false);
    }
  }, [selectedBranchId]);

  useEffect(() => {
    loadBranches();
  }, [loadBranches]);

  const selectBranch = useCallback((branchId: string) => {
    setSelectedBranchId(branchId);
    // Dispatch custom event for other components to react
    window.dispatchEvent(
      new CustomEvent("kriyopay:branch-change", { detail: { branchId } }),
    );
  }, []);

  const clearBranch = useCallback(() => {
    setSelectedBranchId(null);
    window.dispatchEvent(
      new CustomEvent("kriyopay:branch-change", { detail: { branchId: null } }),
    );
  }, []);

  const getBranchQueryParam = useCallback(() => {
    return selectedBranchId ? `branch_id=${selectedBranchId}` : "";
  }, [selectedBranchId]);

  const buildUrlWithBranch = useCallback(
    (baseUrl: string, extraParams?: Record<string, string>) => {
      const params = new URLSearchParams();
      if (selectedBranchId) params.append("branch_id", selectedBranchId);
      if (extraParams) {
        Object.entries(extraParams).forEach(([key, value]) =>
          params.append(key, value),
        );
      }
      const queryString = params.toString();
      return queryString ? `${baseUrl}?${queryString}` : baseUrl;
    },
    [selectedBranchId],
  );

  return {
    branches,
    selectedBranchId,
    loading,
    error,
    selectBranch,
    clearBranch,
    getBranchQueryParam,
    buildUrlWithBranch,
    reloadBranches: loadBranches,
  };
}

export function useBranchSelector() {
  const { branches, selectedBranchId, selectBranch, clearBranch } =
    useBranchFilter();

  const branchOptions = branches
    .filter((b: Branch) => b.active)
    .map((b: Branch) => ({
      value: b.id,
      label: `${b.name} (${b.code})`,
      isDefault: b.is_default,
    }));

  return {
    branches,
    branchOptions,
    selectedBranchId,
    selectBranch,
    clearBranch,
  };
}
