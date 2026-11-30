"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, useTransition } from "react";

import { SelectField } from "@/components/SelectField";
import { Input } from "@/components/ui/input";
import styles from "@/components/ops.module.css";

export type TableFilterOption = {
  value: string;
  label: string;
  href: string;
};

export function TableFilterSelect({
  label,
  value,
  options,
  inline = false,
}: {
  label: string;
  value: string;
  options: TableFilterOption[];
  inline?: boolean;
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const selected = options.some((option) => option.value === value) ? value : "";

  return (
    <div className={inline ? styles.barFilter : styles.headFilter}>
      <span className={inline ? styles.filterLabel : styles.headFilterLabel}>
        {label}
      </span>
      <SelectField
        value={selected}
        options={options.map((option) => ({
          value: option.value,
          label: option.label,
        }))}
        onValueChange={(next) => {
          const option = options.find((item) => item.value === next);
          if (!option || option.value === selected) return;
          startTransition(() => router.push(option.href, { scroll: false }));
        }}
        disabled={pending}
        ariaLabel={label}
        className={inline ? "w-[130px]" : "w-full"}
      />
    </div>
  );
}

export function TableFilterSearch({
  label,
  value = "",
  basePath,
  params,
  placeholder,
}: {
  label: string;
  value?: string;
  basePath: string;
  params: Record<string, string | undefined>;
  placeholder: string;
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
    }, 300);
    return () => window.clearTimeout(timer);
  }, [text, value, basePath, params, router]);

  return (
    <label className={styles.headFilter}>
      <span className={styles.headFilterLabel}>{label}</span>
      <Input
        ref={inputRef}
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder={placeholder}
        aria-label={placeholder}
        className={`${styles.headFilterInput} h-8 !text-[11px]`}
      />
    </label>
  );
}
