import type { Metadata } from "next";
import "./globals.css";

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
    <html lang="en" className="dark">
      <body className="bg-surface text-on-surface min-h-screen antialiased selection:bg-primary-container selection:text-neutral-dark">
        {children}
      </body>
    </html>
  );
}
