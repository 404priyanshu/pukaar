import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Pukaar",
  description: "A small Hindi voice project.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="top">
          <Link href="/" className="brand">
            Pukaar <span lang="hi">पुकार</span>
          </Link>
        </header>
        <main>{children}</main>
        <footer>Demo only. It never calls a real helpline. Please use made-up details.</footer>
      </body>
    </html>
  );
}
