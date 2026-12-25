import type { Metadata } from "next";
import { Baloo_2, Mukta } from "next/font/google";
import "./globals.css";

// Both fonts are drawn for Hindi and English together, so the two sit well side by side.
const display = Baloo_2({ subsets: ["devanagari", "latin"], variable: "--display" });
const text = Mukta({
  subsets: ["devanagari", "latin"],
  weight: ["400", "500", "600"],
  variable: "--body",
});

export const metadata: Metadata = {
  title: "Pukaar",
  description: "Write a complaint. Pukaar makes the call in Hindi and brings back the number.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${text.variable}`}>
      <body>
        <main>{children}</main>
        <footer>Demo only. It never calls a real helpline. Please use made-up details.</footer>
      </body>
    </html>
  );
}
