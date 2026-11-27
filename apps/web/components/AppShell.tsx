"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AudioLines,
  Bus,
  ChevronRight,
  LayoutDashboard,
  Menu,
  PhoneCall,
  PlugZap,
  Route,
  SlidersHorizontal,
  Sparkles,
  Users,
  X,
} from "lucide-react";

import { BrandMark } from "@/components/BrandMark";

const NAV = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/calls", label: "Calls", icon: PhoneCall },
  { href: "/journeys", label: "Journeys", icon: Route },
  { href: "/passengers", label: "Passengers", icon: Users },
  { href: "/simulator", label: "Test call", icon: AudioLines },
  { href: "/settings", label: "Settings", icon: SlidersHorizontal },
];

function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

function titleForPath(pathname: string): string {
  if (pathname === "/") return "Overview";
  if (pathname.startsWith("/calls/")) return "Call detail";
  const match = NAV.find((item) => isActive(pathname, item.href));
  return match?.label ?? "Overview";
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  return (
    <div className={`shell ${open ? "nav-open" : ""}`}>
      <div className="mobile-scrim" onClick={() => setOpen(false)} aria-hidden="true" />
      <aside className="sidebar">
        <div className="sidebar-head">
          <BrandMark />
          <button className="icon-button sidebar-close" onClick={() => setOpen(false)} aria-label="Close menu">
            <X size={18} />
          </button>
        </div>

        <div className="workspace-label">Sahyadri Roadways</div>
        <nav className="nav">
          <div className="nav-label">Workspace</div>
          {NAV.map((item) => {
            const Icon = item.icon;
            const active = isActive(pathname, item.href);
            return (
              <Link key={item.href} href={item.href} className={`nav-link ${active ? "active" : ""}`}>
                <Icon size={18} strokeWidth={active ? 2.2 : 1.8} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="sidebar-spacer" />

        <div className="campaign-mini">
          <div className="campaign-mini-top">
            <span className="live-dot" />
            <span>Campaign live</span>
            <ChevronRight size={14} />
          </div>
          <strong>Post-journey feedback</strong>
          <span className="campaign-mini-copy">10:00–19:00 IST · 2 attempts max</span>
          <div className="mini-progress">
            <span style={{ width: "74%" }} />
          </div>
          <div className="campaign-mini-foot">
            <span>74% covered</span>
            <span>120 daily cap</span>
          </div>
        </div>

        <div className="sidebar-node">
          <div className="sidebar-node-head">
            <PlugZap size={15} />
            <span>Voice engine</span>
            <span className="node-status">READY</span>
          </div>
          <p>Simulator is ready. Live calling is opt-in when Bolna is configured.</p>
          <Link href="/settings#integrations" className="sidebar-node-link">
            View connections <ChevronRight size={13} />
          </Link>
        </div>

        <div className="user-card">
          <span className="user-avatar">AK</span>
          <span className="user-copy">
            <strong>Aditi Kulkarni</strong>
            <span>Operations lead</span>
          </span>
          <Sparkles size={16} className="user-spark" />
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-button mobile-menu" onClick={() => setOpen(true)} aria-label="Open menu">
              <Menu size={19} />
            </button>
            <div className="breadcrumb">
              <span>BusFeed</span>
              <ChevronRight size={14} />
              <strong>{titleForPath(pathname)}</strong>
            </div>
          </div>
          <div className="topbar-actions">
            <span className="topbar-mode">
              <span className="live-dot amber" />
              Demo workspace
            </span>
          </div>
        </header>

        <main className="content">{children}</main>

        <footer className="app-footer">
          <span>
            <Bus size={14} /> BusFeed · every journey ends with a conversation
          </span>
          <span>Synthetic passengers · no live calls from demo numbers</span>
        </footer>
      </div>
    </div>
  );
}
