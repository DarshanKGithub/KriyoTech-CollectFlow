import Link from "next/link";
import { LocalizedText } from "@/components/language-provider";

export default function NotFound() {
  return (
    <main className="mx-auto max-w-lg px-6 py-16 text-center">
      <h1 className="text-2xl font-semibold">
        <LocalizedText message="Page not found" />
      </h1>
      <p className="mt-2 text-muted-foreground">
        <LocalizedText message="The page may have moved or the link may be incorrect." />
      </p>
      <Link
        href="/"
        className="mt-4 inline-block font-semibold text-forest underline"
      >
        <LocalizedText message="Overview" />
      </Link>
    </main>
  );
}
