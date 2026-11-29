"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  BusFront,
  CircleAlert,
  LayoutDashboard,
  Menu,
  MessageSquareText,
  PanelLeftClose,
  PanelLeftOpen,
  ShieldCheck,
  SlidersHorizontal,
  Smartphone,
  X,
} from "lucide-react";

import { BrandMark } from "@/components/BrandMark";
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { ButtonLink } from "@/components/ButtonLink";
import { PilotMiniStatus } from "@/components/PilotMiniStatus";
import { SIDEBAR_COLLAPSED, SIDEBAR_COOKIE } from "@/lib/sidebar";

const NAV = [
  { href: "/", label: "Home", icon: LayoutDashboard },
  { href: "/feedback", label: "Feedback", icon: MessageSquareText },
  { href: "/issues", label: "Issues", icon: CircleAlert },
  { href: "/trips", label: "Trips", icon: BusFront },
];

const WORKSPACE_NAV = [
  { href: "/conductor", label: "Conductor view", icon: Smartphone },
  { href: "/settings", label: "Pilot controls", icon: SlidersHorizontal },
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
  const match = [...NAV, ...WORKSPACE_NAV].find((item) => isActive(pathname, item.href));
  return match?.label ?? "Home";
}

export function AppShell({
  children,
  initialCollapsed = false,
}: {
  children: React.ReactNode;
  initialCollapsed?: boolean;
}) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(initialCollapsed);
  const closeRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    closeRef.current?.focus();
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        window.requestAnimationFrame(() => menuRef.current?.focus());
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open]);

  // The conductor experience is a focused mobile surface, not the ops shell.
  if (pathname.startsWith("/conductor")) {
    return <>{children}</>;
  }

  function closeMenu() {
    setOpen(false);
    window.requestAnimationFrame(() => menuRef.current?.focus());
  }

  function toggleSidebar() {
    const next = !collapsed;
    setCollapsed(next);
    document.cookie = `${SIDEBAR_COOKIE}=${
      next ? SIDEBAR_COLLAPSED : "expanded"
    }; path=/; max-age=31536000; samesite=lax`;
  }

  return (
    <div className={`shell ${open ? "nav-open" : ""} ${collapsed ? "sidebar-collapsed" : ""}`}>
      <nav className="skip-nav" aria-label="Skip navigation">
        <a className="skip-link" href="#main-content">
          Skip to content
        </a>
      </nav>
      <div className="mobile-scrim" onClick={closeMenu} aria-hidden="true" />
      <aside className="sidebar" id="app-sidebar">
        <div className="sidebar-head">
          <BrandMark />
          <button
            type="button"
            className="icon-button sidebar-collapse"
            onClick={toggleSidebar}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
          </button>
          <button
            ref={closeRef}
            type="button"
            className="icon-button sidebar-close"
            onClick={closeMenu}
            aria-label="Close menu"
          >
            <X size={18} />
          </button>
        </div>

        <div className="workspace-label">Pilot workspace</div>
        <nav className="nav" aria-label="Main navigation">
          <div className="nav-label">Operations</div>
          {NAV.map((item) => {
            const Icon = item.icon;
            const active = isActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`nav-link ${active ? "active" : ""}`}
                aria-current={active ? "page" : undefined}
                aria-label={collapsed ? item.label : undefined}
                title={collapsed ? item.label : undefined}
                onClick={() => setOpen(false)}
              >
                <Icon size={18} strokeWidth={active ? 2.2 : 1.8} />
                <span>{item.label}</span>
              </Link>
            );
          })}

          <div className="nav-label nav-label-spaced">Workspace</div>
          {WORKSPACE_NAV.map((item) => {
            const Icon = item.icon;
            const active = isActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`nav-link ${active ? "active" : ""}`}
                aria-current={active ? "page" : undefined}
                aria-label={collapsed ? item.label : undefined}
                title={collapsed ? item.label : undefined}
                onClick={() => setOpen(false)}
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

      <div className="main" inert={open}>
        <header className="topbar">
          <div className="topbar-left">
            <button
              ref={menuRef}
              type="button"
              className="icon-button mobile-menu"
              onClick={() => setOpen(true)}
              aria-label="Open menu"
              aria-expanded={open}
              aria-controls="app-sidebar"
            >
              <Menu size={19} />
            </button>
            <Breadcrumb className="breadcrumb">
              <BreadcrumbList className="text-xs">
                <BreadcrumbItem>
                  <BreadcrumbLink render={<Link href="/" />}>BusFeed</BreadcrumbLink>
                </BreadcrumbItem>
                <BreadcrumbSeparator />
                <BreadcrumbItem>
                  <BreadcrumbPage className="font-semibold">
                    {titleForPath(pathname)}
                  </BreadcrumbPage>
                </BreadcrumbItem>
              </BreadcrumbList>
            </Breadcrumb>
          </div>
          <div className="topbar-actions">
            <ButtonLink href="/conductor" className="topbar-conductor">
              <Smartphone size={14} /> Conductor view
            </ButtonLink>
            <span className="topbar-mode">
              <span className="live-dot muted" />
              Internal pilot
            </span>
          </div>
        </header>

        <main className="content" id="main-content">
          {children}
        </main>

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
