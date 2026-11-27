"use client";

import { createContext, Suspense, useCallback, useContext, useEffect, useState } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { API_URL } from "@/lib/api";

interface ThemeConfig {
  primaryColor: string;
  secondaryColor: string;
  companyName: string;
  logoLight?: string;
  logoDark?: string;
  favicon?: string;
  loginBackground?: string;
  supportEmail?: string;
  termsUrl?: string;
  privacyUrl?: string;
}

const defaultTheme: ThemeConfig = {
  primaryColor: "#1F3D2B",
  secondaryColor: "#4A6B3D",
  companyName: "KriyoPay",
  supportEmail: "support@kriyopay.com",
  termsUrl: "/terms",
  privacyUrl: "/privacy",
};

interface ThemeContextType {
  theme: ThemeConfig;
  loading: boolean;
  refreshTheme: () => Promise<void>;
}

const ThemeContext = createContext<ThemeContextType>({
  theme: defaultTheme,
  loading: true,
  refreshTheme: async () => {},
});

function RefreshThemeOnNavigation({ refresh }: { refresh: () => Promise<void> }) {
  const pathname = usePathname();
  const search = useSearchParams()?.toString();

  useEffect(() => {
    if (localStorage.getItem("kriyopay_workspace")) void refresh();
  }, [pathname, search, refresh]);

  return null;
}

export function WhiteLabelThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<ThemeConfig>(defaultTheme);
  const [loading, setLoading] = useState(true);

  const fetchTheme = useCallback(async () => {
    try {
      const workspaceKey = localStorage.getItem("kriyopay_workspace");
      const res = await fetch(`${API_URL}/whitelabel/theme`, {
        headers: {
          "Content-Type": "application/json",
          ...(workspaceKey && { "X-Workspace": workspaceKey }),
        },
      });
      
      if (res.ok) {
        const data = await res.json();
        setTheme({ ...defaultTheme, ...data });
      }
    } catch (error) {
      console.warn("Failed to fetch theme:", error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchTheme();

    // Listen for workspace changes
    const handleStorage = (event: StorageEvent) => {
      if (event.key === "kriyopay_workspace") {
        fetchTheme();
      }
    };

    window.addEventListener("storage", handleStorage);
    return () => window.removeEventListener("storage", handleStorage);
  }, [fetchTheme]);

  // Apply CSS variables to document root
  useEffect(() => {
    if (!loading) {
      const root = document.documentElement;
      root.style.setProperty("--color-primary", theme.primaryColor);
      root.style.setProperty("--color-secondary", theme.secondaryColor);
      
      // Update favicon
      if (theme.favicon) {
        let link = document.querySelector('link[rel="icon"]') as HTMLLinkElement;
        if (!link) {
          link = document.createElement("link");
          link.rel = "icon";
          document.head.appendChild(link);
        }
        link.href = theme.favicon;
      }
      
      // Update document title
      document.title = `${theme.companyName} - Business Operations`;
    }
  }, [theme, loading]);

  return (
    <>
      <Suspense fallback={null}>
        <RefreshThemeOnNavigation refresh={fetchTheme} />
      </Suspense>
      {loading ? (
        <div className="min-h-screen flex items-center justify-center bg-gray-50">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
        </div>
      ) : (
        <ThemeContext.Provider value={{ theme, loading, refreshTheme: fetchTheme }}>
          {children}
        </ThemeContext.Provider>
      )}
    </>
  );
}

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within WhiteLabelThemeProvider");
  }
  return context;
}

export function useCompanyName() {
  const { theme } = useTheme();
  return theme.companyName;
}

export function usePrimaryColor() {
  const { theme } = useTheme();
  return theme.primaryColor;
}

export function useSecondaryColor() {
  const { theme } = useTheme();
  return theme.secondaryColor;
}
