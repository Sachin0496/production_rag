import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "DocuMind RAG",
  description: "Understand any GitHub repository — grounded answers, citations, and insights.",
};

/** Root layout: global styles, top navigation, and page container. */
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="border-b border-[var(--color-border)] bg-[var(--color-panel)]">
          <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
            <Link href="/" className="flex items-center gap-2 text-lg font-semibold">
              <span className="text-[var(--color-accent)]">◆</span> DocuMind RAG
            </Link>
            <span className="text-sm text-[var(--color-muted)]">
              GitHub repository understanding assistant
            </span>
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
