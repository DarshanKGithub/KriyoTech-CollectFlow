import { Metadata } from "next";

export const metadata: Metadata = {
  title: "Partner Portal | KriyoPay",
  description: "KriyoPay Partner & Vendor Portal",
};

export default function PortalLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
