import type { Metadata } from "next";
import {
  Anek_Devanagari,
  Instrument_Serif,
  JetBrains_Mono,
  Plus_Jakarta_Sans,
} from "next/font/google";
import "./globals.css";

const sans = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-sans",
});

const devanagari = Anek_Devanagari({
  subsets: ["devanagari", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-devanagari",
});

const serif = Instrument_Serif({
  subsets: ["latin"],
  weight: "400",
  style: ["normal", "italic"],
  variable: "--font-serif",
});

const mono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-mono",
});

export const metadata: Metadata = {
  title: "Pukaar — Voice helpline agent",
  description: "Write a complaint in your language. Pukaar makes the call in Hindi and brings back a verified number.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="en"
      className={`${sans.variable} ${devanagari.variable} ${serif.variable} ${mono.variable}`}
    >
      <body>
        <main>{children}</main>
        <footer>
          <span>Demo only</span>
          <span className="dot" aria-hidden="true">·</span>
          <span>Never calls a real helpline</span>
          <span className="dot" aria-hidden="true">·</span>
          <span>Please use made-up details</span>
        </footer>
      </body>
    </html>
  );
}
