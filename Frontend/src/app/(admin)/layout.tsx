import { Metadata } from "next";

export const metadata: Metadata = {
  title: "Admin Console | KriyoPay",
  description: "KriyoPay Administration Panel",
};

export default function AdminLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
