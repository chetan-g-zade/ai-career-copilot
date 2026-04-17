"use client";

import Link from "next/link";
import { MapPin, Briefcase, TrendingUp, ExternalLink } from "lucide-react";
import { ScoreBadge } from "./ScoreBadge";
import { SkillChip } from "./SkillChip";
import { formatSalary, humanise } from "@/lib/utils";
import type { MatchData } from "@/hooks/useMatches";

interface MatchCardProps {
  match: MatchData;
}

const RECOMMENDATION_LABEL: Record<string, string> = {
  strong_match: "Strong Match",
  good_match: "Good Match",
  possible_match: "Possible Match",
  weak_match: "Weak Match",
  no_match: "No Match",
};

export function MatchCard({ match }: MatchCardProps) {
  const salary = formatSalary(match.job_salary_min, match.job_salary_max);
  const recLabel = RECOMMENDATION_LABEL[match.recommendation] ?? match.recommendation;

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 hover:border-slate-700 hover:bg-slate-900/90 transition-all group">
      <div className="p-5 flex gap-4">
        {/* Score ring */}
        <div className="shrink-0 pt-1">
          <ScoreBadge score={match.overall_score} grade={match.grade} size="md" />
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0 space-y-3">
          {/* Header */}
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <h3 className="font-semibold text-white text-base leading-tight truncate">
                {match.job_title}
              </h3>
              <p className="text-slate-400 text-sm mt-0.5">{match.job_company}</p>
            </div>
            <span className="shrink-0 text-xs font-medium text-slate-500 bg-slate-800 px-2 py-1 rounded-md">
              {recLabel}
            </span>
          </div>

          {/* Meta row */}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
            <span className="flex items-center gap-1">
              <MapPin className="w-3 h-3" />
              {match.job_is_remote ? "Remote" : match.job_location}
            </span>
            <span className="flex items-center gap-1">
              <Briefcase className="w-3 h-3" />
              {humanise(match.job_employment_type)}
            </span>
            <span className="flex items-center gap-1">
              <TrendingUp className="w-3 h-3" />
              {humanise(match.job_experience_level)}
            </span>
            {salary !== "Salary not disclosed" && (
              <span className="text-emerald-500 font-medium">{salary}</span>
            )}
          </div>

          {/* AI summary */}
          {match.score.ai_summary && (
            <p className="text-sm text-slate-400 leading-relaxed line-clamp-2">
              {match.score.ai_summary}
            </p>
          )}

          {/* Skills */}
          <div className="flex flex-wrap gap-1.5">
            {match.score.matching_skills.slice(0, 5).map((s) => (
              <SkillChip key={s} label={s} variant="match" />
            ))}
            {match.score.missing_skills.slice(0, 3).map((s) => (
              <SkillChip key={s} label={s} variant="missing" />
            ))}
          </div>

          {/* Actions */}
          <div className="flex items-center gap-3 pt-1">
            <Link
              href={`/dashboard/matches/${match.id}/skill-gap`}
              className="text-xs text-blue-400 hover:text-blue-300 font-medium transition-colors"
            >
              View skill gap →
            </Link>
            {match.job_apply_url && (
              <a
                href={match.job_apply_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-white transition-colors"
              >
                Apply <ExternalLink className="w-3 h-3" />
              </a>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
