import type { Metadata } from "next";
import { Geist, Mukta } from "next/font/google";
import "./globals.css";
import { Header } from "./header";

const sans = Geist({ subsets: ["latin"], variable: "--sans" });
const devanagari = Mukta({
  subsets: ["devanagari"],
  weight: ["400", "600", "700"],
  variable: "--hindi",
});

export const metadata: Metadata = {
  title: "Pukaar — Your electricity helpline assistant",
  description:
    "Write a complaint in your language. Pukaar makes the call in Hindi and checks the complaint number for you.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${sans.variable} ${devanagari.variable}`}>
      <body>
        <Header />
        <main>{children}</main>
        <footer>Demo only. No real helplines are called.</footer>
      </body>
    </html>
  );
}
