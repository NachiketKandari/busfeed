import type { Metadata, Viewport } from "next";
import { cookies } from "next/headers";
import "./globals.css";

import { AppShell } from "@/components/AppShell";
import { SIDEBAR_COLLAPSED, SIDEBAR_COOKIE } from "@/lib/sidebar";

export const metadata: Metadata = {
  title: "BusFeed - voice-first bus operations",
  description:
    "The conductor speaks, riders get a call in their language, and ops sees the trip.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default async function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const cookieStore = await cookies();
  const collapsed = cookieStore.get(SIDEBAR_COOKIE)?.value === SIDEBAR_COLLAPSED;

  return (
    <html lang="en">
      <body>
        <AppShell initialCollapsed={collapsed}>{children}</AppShell>
      </body>
    </html>
  );
}
