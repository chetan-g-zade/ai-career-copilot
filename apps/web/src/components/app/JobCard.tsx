"use client";

import { MapPin, Briefcase, TrendingUp, ExternalLink, Wifi } from "lucide-react";
import { SkillChip } from "./SkillChip";
import { formatSalary, humanise } from "@/lib/utils";
import type { JobData } from "@/hooks/useJobs";

interface JobCardProps {
  job: JobData;
}

export function JobCard({ job }: JobCardProps) {
  const salary = formatSalary(job.salary?.min_amount, job.salary?.max_amount);

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 hover:border-slate-700 hover:bg-slate-900/90 transition-all p-5 space-y-3">
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <h3 className="font-semibold text-white text-base leading-tight">
              {job.title}
            </h3>
            {job.is_remote && (
              <span className="inline-flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wide bg-blue-500/15 text-blue-400 px-2 py-0.5 rounded-full">
                <Wifi className="w-2.5 h-2.5" /> Remote
              </span>
            )}
          </div>
          <p className="text-slate-400 text-sm mt-0.5">{job.company}</p>
        </div>
        {job.apply_url && (
          <a
            href={job.apply_url}
            target="_blank"
            rel="noopener noreferrer"
            className="shrink-0 inline-flex items-center gap-1.5 text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white px-3 py-1.5 rounded-lg transition-colors"
          >
            Apply <ExternalLink className="w-3 h-3" />
          </a>
        )}
      </div>

      {/* Meta */}
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
        <span className="flex items-center gap-1">
          <MapPin className="w-3 h-3" />
          {job.location}
        </span>
        <span className="flex items-center gap-1">
          <Briefcase className="w-3 h-3" />
          {humanise(job.employment_type)}
        </span>
        <span className="flex items-center gap-1">
          <TrendingUp className="w-3 h-3" />
          {humanise(job.experience_level)}
        </span>
        {salary !== "Salary not disclosed" && (
          <span className="text-emerald-500 font-medium">{salary}</span>
        )}
      </div>

      {/* Description */}
      <p className="text-sm text-slate-400 leading-relaxed line-clamp-2">
        {job.description}
      </p>

      {/* Skills */}
      {job.skills_required.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {job.skills_required.slice(0, 6).map((s) => (
            <SkillChip key={s} label={s} variant="neutral" />
          ))}
          {job.skills_required.length > 6 && (
            <span className="text-xs text-slate-500 self-center">
              +{job.skills_required.length - 6} more
            </span>
          )}
        </div>
      )}
    </div>
  );
}
