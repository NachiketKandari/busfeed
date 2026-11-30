"use client";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";

export type SelectOption = {
  value: string;
  label: string;
};

// Base UI treats "" as "no value", but the ops filters and the conductor form
// use "" for a real option ("All", "Whole trip"). Encode it so those labels
// still render in the trigger.
const EMPTY_VALUE = "__empty__";

export function SelectField({
  id,
  value,
  options,
  onValueChange,
  placeholder = "Select…",
  className,
  disabled = false,
  size = "default",
  ariaLabel,
  name,
}: {
  id?: string;
  value: string;
  options: SelectOption[];
  onValueChange: (value: string) => void;
  placeholder?: string;
  className?: string;
  disabled?: boolean;
  size?: "sm" | "default";
  ariaLabel?: string;
  name?: string;
}) {
  const encodedOptions = options.map((option) => ({
    ...option,
    value: option.value === "" ? EMPTY_VALUE : option.value,
  }));
  const encodedValue = value === "" ? EMPTY_VALUE : value;

  return (
    <Select
      items={encodedOptions}
      value={encodedValue}
      onValueChange={(next) => {
        const decoded = next === EMPTY_VALUE ? "" : next;
        onValueChange(decoded ?? "");
      }}
      disabled={disabled}
      name={name}
    >
      <SelectTrigger
        id={id}
        size={size}
        aria-label={ariaLabel}
        className={cn("w-full", className)}
      >
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent>
        {encodedOptions.map((option) => (
          <SelectItem key={option.value} value={option.value}>
            {option.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
