import { Metadata } from "next";

export const metadata: Metadata = {
  title: "KriyoPay",
  description: "Business Operations Platform",
};

export default function PublicLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
