import type { ComponentProps } from "react";

import { Card } from "@/components/ui/card";
import styles from "@/components/ops.module.css";
import { cn } from "@/lib/utils";

type PanelProps = ComponentProps<typeof Card> & {
  padded?: boolean;
};

export function Panel({ className, padded = true, ...props }: PanelProps) {
  return (
    <Card
      className={cn(
        "gap-0 rounded-[4px] border border-border bg-card py-0 text-card-foreground shadow-none ring-0",
        padded && styles.panel,
        className,
      )}
      {...props}
    />
  );
}
