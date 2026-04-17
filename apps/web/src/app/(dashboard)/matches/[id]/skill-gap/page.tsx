"use client";

import { use } from "react";
import Link from "next/link";
import {
  ArrowLeft, BookOpen, Zap, FileCheck, Target, Clock, ExternalLink
} from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { ScoreBadge } from "@/components/app/ScoreBadge";
import { SkillChip } from "@/components/app/SkillChip";
import { useSkillGap } from "@/hooks/useMatches";
import { humanise } from "@/lib/utils";

const SEVERITY_STYLES: Record<string, string> = {
  critical: "text-red-400 bg-red-500/10 border-red-500/20",
  moderate: "text-amber-400 bg-amber-500/10 border-amber-500/20",
  minor: "text-blue-400 bg-blue-500/10 border-blue-500/20",
  none: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
};

const IMPORTANCE_BADGE: Record<string, string> = {
  required: "text-red-400 bg-red-500/10",
  highly_desired: "text-amber-400 bg-amber-500/10",
  nice_to_have: "text-slate-400 bg-slate-700",
};

function LoadingSkeleton() {
  return (
    <div className="space-y-6">
      <Skeleton className="h-24 w-full" />
      <Skeleton className="h-40 w-full" />
      <Skeleton className="h-60 w-full" />
    </div>
  );
}

export default function SkillGapPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { data, isLoading, error } = useSkillGap(id);

  if (isLoading) return <LoadingSkeleton />;

  if (error || !data) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-800/20 p-8 text-center">
        <p className="text-slate-400">
          Could not load skill gap analysis. The match may no longer exist.
        </p>
        <Link href="/dashboard/matches" className="text-blue-400 text-sm mt-3 inline-block hover:underline">
          ← Back to matches
        </Link>
      </div>
    );
  }

  const { analysis } = data;
  const severityStyle = SEVERITY_STYLES[analysis.gap_severity] ?? SEVERITY_STYLES.moderate;

  return (
    <div className="space-y-6 max-w-3xl">
      {/* Back */}
      <Link
        href="/dashboard/matches"
        className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-slate-200 transition-colors"
      >
        <ArrowLeft className="w-3.5 h-3.5" /> Back to matches
      </Link>

      {/* Header card */}
      <div className="rounded-xl border border-slate-800 bg-slate-800/30 p-6 flex items-start gap-5">
        <ScoreBadge score={data.overall_score} grade="" size="lg" />
        <div className="flex-1 min-w-0">
          <h1 className="text-xl font-bold text-white">{data.job_title}</h1>
          <p className="text-slate-400 text-sm">{data.job_company}</p>
          <div className="flex items-center gap-3 mt-3">
            <span className={`text-xs font-semibold px-3 py-1 rounded-full border ${severityStyle}`}>
              {humanise(analysis.gap_severity)} gap
            </span>
            <span className="flex items-center gap-1.5 text-xs text-slate-400">
              <Clock className="w-3 h-3" />
              {analysis.readiness_estimate}
            </span>
            {data.cached && (
              <span className="text-xs text-slate-600">cached</span>
            )}
          </div>
        </div>
      </div>

      {/* Overall advice */}
      {analysis.overall_advice && (
        <div className="rounded-xl border border-blue-500/20 bg-blue-500/5 p-5">
          <p className="text-sm text-blue-200 leading-relaxed">{analysis.overall_advice}</p>
        </div>
      )}

      {/* Quick wins */}
      {analysis.quick_wins.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-800/20 p-5">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-200 mb-3">
            <Zap className="w-4 h-4 text-amber-400" />
            Quick Wins
          </h2>
          <ul className="space-y-2">
            {analysis.quick_wins.map((w, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-slate-300">
                <span className="text-amber-400 mt-0.5 shrink-0">→</span>
                {w}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Critical gaps */}
      {analysis.critical_gaps.length > 0 && (
        <div className="space-y-3">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-200">
            <Target className="w-4 h-4 text-red-400" />
            Skill Gaps to Address
          </h2>
          {analysis.critical_gaps.map((gap, i) => (
            <div key={i} className="rounded-xl border border-slate-800 bg-slate-800/20 p-5 space-y-3">
              <div className="flex items-center justify-between gap-3">
                <SkillChip label={gap.skill} variant="missing" />
                <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${IMPORTANCE_BADGE[gap.importance] ?? ""}`}>
                  {humanise(gap.importance)}
                </span>
              </div>
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <span>Current: <span className="text-slate-300">{humanise(gap.current_level)}</span></span>
                <span className="text-slate-600">→</span>
                <span>Target: <span className="text-slate-300">{humanise(gap.target_level)}</span></span>
              </div>
              {gap.learning_resources.length > 0 && (
                <div className="space-y-2">
                  {gap.learning_resources.slice(0, 3).map((res, j) => (
                    <div key={j} className="flex items-center justify-between gap-3 p-3 rounded-lg bg-slate-900/60">
                      <div className="min-w-0">
                        <p className="text-sm text-slate-200 font-medium truncate">{res.title}</p>
                        <p className="text-xs text-slate-500 mt-0.5">
                          {res.provider}
                          {res.estimated_hours && ` · ${res.estimated_hours}h`}
                          {res.is_free && <span className="text-emerald-400 ml-1.5">Free</span>}
                        </p>
                      </div>
                      {res.url && (
                        <a
                          href={res.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="shrink-0 text-blue-400 hover:text-blue-300"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                        </a>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Learning path */}
      {analysis.learning_path.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-800/20 p-5">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-200 mb-4">
            <BookOpen className="w-4 h-4 text-blue-400" />
            Learning Roadmap
          </h2>
          <div className="space-y-4">
            {analysis.learning_path.map((phase) => (
              <div key={phase.phase} className="flex gap-4">
                <div className="flex flex-col items-center">
                  <div className="w-7 h-7 rounded-full bg-blue-600/20 border border-blue-600/40 flex items-center justify-center text-xs font-bold text-blue-400 shrink-0">
                    {phase.phase}
                  </div>
                  {phase.phase < analysis.learning_path.length && (
                    <div className="flex-1 w-px bg-slate-800 my-1" />
                  )}
                </div>
                <div className="flex-1 pb-4">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <p className="font-medium text-slate-200 text-sm">{phase.title}</p>
                    <span className="text-xs text-slate-500 shrink-0">
                      {phase.duration_weeks}w
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-1.5 mb-2">
                    {phase.focus_areas.map((area) => (
                      <SkillChip key={area} label={area} variant="neutral" />
                    ))}
                  </div>
                  {phase.milestone && (
                    <p className="text-xs text-slate-500 flex items-center gap-1">
                      <FileCheck className="w-3 h-3 text-emerald-500/70" />
                      {phase.milestone}
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Resume improvements */}
      {analysis.resume_improvements.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-800/20 p-5">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-200 mb-3">
            <FileCheck className="w-4 h-4 text-emerald-400" />
            Resume Improvements
          </h2>
          <ul className="space-y-2">
            {analysis.resume_improvements.map((tip, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-slate-300">
                <span className="text-emerald-400 mt-0.5 shrink-0">✓</span>
                {tip}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
