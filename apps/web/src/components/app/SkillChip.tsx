"use client";

import { cn } from "@/lib/utils";

type SkillChipVariant = "match" | "missing" | "neutral" | "preferred";

interface SkillChipProps {
  label: string;
  variant?: SkillChipVariant;
  className?: string;
}

const VARIANT_STYLES: Record<SkillChipVariant, string> = {
  match:
    "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20",
  missing:
    "bg-red-500/10 text-red-400 border border-red-500/20",
  preferred:
    "bg-blue-500/10 text-blue-400 border border-blue-500/20",
  neutral:
    "bg-slate-800 text-slate-300 border border-slate-700",
};

const VARIANT_ICONS: Record<SkillChipVariant, string> = {
  match: "✓",
  missing: "✗",
  preferred: "◇",
  neutral: "",
};

export function SkillChip({ label, variant = "neutral", className }: SkillChipProps) {
  const icon = VARIANT_ICONS[variant];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium",
        VARIANT_STYLES[variant],
        className
      )}
    >
      {icon && <span className="text-[10px] leading-none">{icon}</span>}
      {label}
    </span>
  );
}
