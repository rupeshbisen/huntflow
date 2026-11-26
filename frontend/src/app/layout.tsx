import type { Metadata } from "next";
import { Plus_Jakarta_Sans, Space_Grotesk, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-jakarta",
  weight: ["400", "500", "600", "700"],
});

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  variable: "--font-space",
  weight: ["500", "600", "700"],
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains",
  weight: ["400", "500", "600"],
});

export const metadata: Metadata = {
  title: "HuntFlow — Autonomous 24/7 AI Job & Freelance Hunter",
  description:
    "Autonomous job & freelance hunting, profile sync, ATS CV tailoring & Playwright auto-apply for LinkedIn, Naukri, Greenhouse, Lever, Upwork, Glassdoor, and Monster.",
  icons: {
    icon: [
      { url: "/android-chrome.png", type: "image/png" },
      { url: "/logo.png", type: "image/png" },
    ],
    apple: "/apple-touch-icon.png",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`dark ${plusJakarta.variable} ${spaceGrotesk.variable} ${jetbrainsMono.variable}`}
    >
      <body className="bg-surface text-on-surface min-h-screen antialiased selection:bg-primary-container selection:text-neutral-dark">
        {children}
      </body>
    </html>
  );
}
