"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Input } from "@/components/ui/input";
import styles from "@/components/ops.module.css";

export function FilterSearch({
  value = "",
  basePath,
  params,
  placeholder,
  label,
}: {
  value?: string;
  basePath: string;
  params: Record<string, string | undefined>;
  placeholder: string;
  label: string;
}) {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [text, setText] = useState(value);

  useEffect(() => {
    if (document.activeElement !== inputRef.current) setText(value);
  }, [value]);

  useEffect(() => {
    const needle = text.trim();
    if (needle === value.trim()) return;
    const timer = window.setTimeout(() => {
      const query = new URLSearchParams();
      for (const [key, item] of Object.entries(params)) {
        if (item) query.set(key, item);
      }
      if (needle) query.set("q", needle);
      else query.delete("q");
      const search = query.toString();
      router.replace(search ? `${basePath}?${search}` : basePath, {
        scroll: false,
      });
    }, 350);
    return () => window.clearTimeout(timer);
  }, [text, value, basePath, params, router]);

  return (
    <div className={styles.filterSearch}>
      <span className={styles.filterLabel}>{label}</span>
      <Input
        ref={inputRef}
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder={placeholder}
        aria-label={placeholder}
        className="h-8 w-full min-w-0 !text-[11px]"
      />
    </div>
  );
}
