import "./globals.css";
import type { Metadata, Viewport } from "next";
import { AppRouterCacheProvider } from "@mui/material-nextjs/v14-appRouter";
import { FormNavigationGuard } from "@/components/form-navigation-guard";
import { LanguageProvider } from "@/components/language-provider";
import { MuiProvider } from "@/components/mui-provider";
import { PartnerBrandProvider } from "@/components/partner-brand";
import { ProductDialogs } from "@/components/product-dialogs";
import { WhiteLabelThemeProvider } from "@/components/WhiteLabelThemeProvider";
import { WorkspaceShell } from "@/components/workspace-shell";
import { brandColors } from "@/lib/brand-colors";

export const metadata: Metadata = {
  title: "KriyoPay · Business Operations",
  description:
    "Finance and fleet operations control center for growing businesses",
};

export const viewport: Viewport = { themeColor: brandColors.green };

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <WhiteLabelThemeProvider>
          <LanguageProvider>
            <AppRouterCacheProvider>
              <PartnerBrandProvider>
                <MuiProvider>
                  <ProductDialogs>
                    <FormNavigationGuard>
                      <WorkspaceShell>{children}</WorkspaceShell>
                    </FormNavigationGuard>
                  </ProductDialogs>
                </MuiProvider>
              </PartnerBrandProvider>
            </AppRouterCacheProvider>
          </LanguageProvider>
        </WhiteLabelThemeProvider>
      </body>
    </html>
  );
}
