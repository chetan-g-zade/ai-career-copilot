"use client";

import { cn } from "@/lib/utils";

interface ScoreBadgeProps {
  score: number;
  grade: string;
  size?: "sm" | "md" | "lg";
  className?: string;
}

const SIZE_MAP = {
  sm: { r: 18, stroke: 3, viewBox: 48, fontSize: "text-xs" },
  md: { r: 26, stroke: 4, viewBox: 64, fontSize: "text-sm" },
  lg: { r: 38, stroke: 5, viewBox: 92, fontSize: "text-lg" },
};

function scoreToColour(score: number): { ring: string; text: string; bg: string } {
  if (score >= 85) return { ring: "#10b981", text: "text-emerald-400", bg: "bg-emerald-500/10" };
  if (score >= 70) return { ring: "#3b82f6", text: "text-blue-400", bg: "bg-blue-500/10" };
  if (score >= 55) return { ring: "#f59e0b", text: "text-amber-400", bg: "bg-amber-500/10" };
  return { ring: "#ef4444", text: "text-red-400", bg: "bg-red-500/10" };
}

export function ScoreBadge({ score, grade, size = "md", className }: ScoreBadgeProps) {
  const { r, stroke, viewBox, fontSize } = SIZE_MAP[size];
  const { ring, text, bg } = scoreToColour(score);
  const circumference = 2 * Math.PI * r;
  const filled = circumference * (score / 100);
  const cx = viewBox / 2;

  return (
    <div className={cn("flex flex-col items-center gap-1", className)}>
      <div className="relative">
        <svg
          width={viewBox}
          height={viewBox}
          viewBox={`0 0 ${viewBox} ${viewBox}`}
          className="-rotate-90"
        >
          {/* Track */}
          <circle
            cx={cx}
            cy={cx}
            r={r}
            fill="none"
            stroke="#1e293b"
            strokeWidth={stroke}
          />
          {/* Progress */}
          <circle
            cx={cx}
            cy={cx}
            r={r}
            fill="none"
            stroke={ring}
            strokeWidth={stroke}
            strokeDasharray={`${filled} ${circumference - filled}`}
            strokeLinecap="round"
          />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className={cn("font-bold tabular-nums", fontSize, text)}>
            {score}
          </span>
        </div>
      </div>
      <span
        className={cn(
          "text-xs font-semibold px-2 py-0.5 rounded-full",
          bg,
          text
        )}
      >
        {grade}
      </span>
    </div>
  );
}
