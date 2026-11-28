"use client";

import { useRouter } from "next/navigation";
import { type MouseEvent, type ReactNode, useTransition } from "react";

export function FilterLink({
  href,
  active = false,
  className,
  children,
}: {
  href: string;
  active?: boolean;
  className?: string;
  children: ReactNode;
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  function navigate(event: MouseEvent<HTMLAnchorElement>) {
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) {
      return;
    }
    event.preventDefault();
    const current = `${window.location.pathname}${window.location.search}`;
    if (href === current) return;
    startTransition(() => router.push(href, { scroll: false }));
  }

  return (
    <a
      href={href}
      className={className}
      aria-current={active ? "page" : undefined}
      aria-busy={pending || undefined}
      data-pending={pending ? "true" : undefined}
      onClick={navigate}
    >
      {children}
    </a>
  );
}
