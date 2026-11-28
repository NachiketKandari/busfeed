"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  BusFront,
  ChevronRight,
  CircleAlert,
  LayoutDashboard,
  Menu,
  MessageSquareText,
  ShieldCheck,
  Smartphone,
  X,
} from "lucide-react";

import { BrandMark } from "@/components/BrandMark";
import { PilotMiniStatus } from "@/components/PilotMiniStatus";

const NAV = [
  { href: "/", label: "Home", icon: LayoutDashboard },
  { href: "/feedback", label: "Feedback", icon: MessageSquareText },
  { href: "/issues", label: "Issues", icon: CircleAlert },
  { href: "/trips", label: "Trips", icon: BusFront },
  { href: "/conductor", label: "Conductor view", icon: Smartphone },
];

function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

function titleForPath(pathname: string): string {
  if (pathname === "/") return "Home";
  if (pathname.startsWith("/feedback/")) return "Feedback detail";
  if (pathname.startsWith("/issues/")) return "Issue detail";
  if (pathname.startsWith("/trips/")) return "Trip detail";
  const match = NAV.find((item) => isActive(pathname, item.href));
  return match?.label ?? "Home";
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  // The conductor experience is a focused mobile surface, not the ops shell.
  if (pathname.startsWith("/conductor")) {
    return <>{children}</>;
  }

  return (
    <div className={`shell ${open ? "nav-open" : ""}`}>
      <div className="mobile-scrim" onClick={() => setOpen(false)} aria-hidden="true" />
      <aside className="sidebar">
        <div className="sidebar-head">
          <BrandMark />
          <button
            className="icon-button sidebar-close"
            onClick={() => setOpen(false)}
            aria-label="Close menu"
          >
            <X size={18} />
          </button>
        </div>

        <div className="workspace-label">Pilot workspace</div>
        <nav className="nav">
          <div className="nav-label">Operations</div>
          {NAV.map((item) => {
            const Icon = item.icon;
            const active = isActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`nav-link ${active ? "active" : ""}`}
              >
                <Icon size={18} strokeWidth={active ? 2.2 : 1.8} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="sidebar-spacer" />

        <PilotMiniStatus />

        <div className="sidebar-node">
          <div className="sidebar-node-head">
            <ShieldCheck size={15} />
            <span>Private pilot</span>
          </div>
          <p>
            Internal operations only. Live testers are privately allowlisted; synthetic
            passengers are never dialled.
          </p>
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="icon-button mobile-menu"
              onClick={() => setOpen(true)}
              aria-label="Open menu"
            >
              <Menu size={19} />
            </button>
            <div className="breadcrumb">
              <span>BusFeed</span>
              <ChevronRight size={14} />
              <strong>{titleForPath(pathname)}</strong>
            </div>
          </div>
          <div className="topbar-actions">
            <Link href="/conductor" className="button button-small button-ghost topbar-conductor">
              <Smartphone size={14} /> Conductor view
            </Link>
            <span className="topbar-mode">
              <span className="live-dot muted" />
              Internal pilot
            </span>
          </div>
        </header>

        <main className="content">{children}</main>

        <footer className="app-footer">
          <span>
            <BusFront size={14} /> BusFeed · internal operations
          </span>
          <span>Synthetic demo calls are labelled · live testers are allowlisted</span>
        </footer>
      </div>
    </div>
  );
}
