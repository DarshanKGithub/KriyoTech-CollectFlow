import { Metadata } from "next";

export const metadata: Metadata = {
  title: "Authentication | KriyoPay",
  description: "Sign in to your KriyoPay account",
};

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
