"use client";

import { useState } from "react";
import { FileText, ChevronDown, ChevronUp } from "lucide-react";
import { ResumeUploader } from "@/components/app/ResumeUploader";
import { SkillChip } from "@/components/app/SkillChip";
import { Skeleton } from "@/components/ui/skeleton";
import { useResumes, useResume } from "@/hooks/useResume";
import { humanise } from "@/lib/utils";

function ParsedDataViewer({ resumeId }: { resumeId: string }) {
  const { data: resume, isLoading } = useResume(resumeId);
  const [showRaw, setShowRaw] = useState(false);

  if (isLoading) {
    return (
      <div className="space-y-3 mt-4">
        {[1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-16 w-full" />
        ))}
      </div>
    );
  }
  if (!resume?.parsed_data) return null;

  const p = resume.parsed_data;
  const allSkills = [
    ...(p.skills.technical ?? []),
    ...(p.skills.tools ?? []),
    ...(p.skills.frameworks ?? []),
  ];

  return (
    <div className="mt-6 space-y-6">
      {/* Personal info */}
      <div className="rounded-xl border border-slate-800 bg-slate-800/20 p-5">
        <h3 className="text-sm font-semibold text-slate-300 mb-3">Profile</h3>
        <div className="grid grid-cols-2 gap-x-8 gap-y-2 text-sm">
          <div>
            <span className="text-slate-500">Name</span>
            <p className="text-white font-medium">{p.personal_info.full_name}</p>
          </div>
          {p.seniority_level && (
            <div>
              <span className="text-slate-500">Level</span>
              <p className="text-white font-medium">{humanise(p.seniority_level)}</p>
            </div>
          )}
          {p.total_years_experience && (
            <div>
              <span className="text-slate-500">Experience</span>
              <p className="text-white font-medium">{p.total_years_experience} years</p>
            </div>
          )}
          {p.personal_info.location && (
            <div>
              <span className="text-slate-500">Location</span>
              <p className="text-white font-medium">{p.personal_info.location}</p>
            </div>
          )}
        </div>
        {p.summary && (
          <p className="text-slate-400 text-sm mt-3 leading-relaxed">{p.summary}</p>
        )}
      </div>

      {/* Skills */}
      {allSkills.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-800/20 p-5">
          <h3 className="text-sm font-semibold text-slate-300 mb-3">Skills</h3>
          <div className="flex flex-wrap gap-2">
            {allSkills.map((s) => (
              <SkillChip key={s} label={s} variant="neutral" />
            ))}
          </div>
        </div>
      )}

      {/* Experience */}
      {p.experience.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-800/20 p-5">
          <h3 className="text-sm font-semibold text-slate-300 mb-3">Experience</h3>
          <div className="space-y-4">
            {p.experience.slice(0, 4).map((exp, i) => (
              <div key={i} className="flex gap-3">
                <div className="w-1 shrink-0 rounded-full bg-slate-700 mt-1" />
                <div>
                  <p className="text-white font-medium text-sm">{exp.title}</p>
                  <p className="text-slate-400 text-xs">{exp.company}</p>
                  <p className="text-slate-600 text-xs mt-0.5">
                    {exp.start_date ?? "?"} — {exp.is_current ? "Present" : (exp.end_date ?? "?")}
                  </p>
                  {exp.technologies.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-1.5">
                      {exp.technologies.slice(0, 6).map((t) => (
                        <SkillChip key={t} label={t} variant="neutral" />
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function ResumePage() {
  const { data: resumesData, isLoading } = useResumes();
  const [activeResumeId, setActiveResumeId] = useState<string | null>(null);
  const activeResume = resumesData?.items.find((r) => r.is_active);
  const viewId = activeResumeId ?? activeResume?.id ?? null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Resume</h1>
        <p className="text-slate-400 mt-1">
          Upload your resume and let AI extract your skills and experience.
        </p>
      </div>

      {/* Uploader */}
      <div className="rounded-xl border border-slate-800 bg-slate-800/20 p-6">
        <h2 className="text-sm font-semibold text-slate-300 mb-4">
          {activeResume ? "Upload a new version" : "Upload your resume"}
        </h2>
        <ResumeUploader onSuccess={(id) => setActiveResumeId(id)} />
      </div>

      {/* Previous resumes */}
      {isLoading && (
        <div className="space-y-3">
          {[1, 2].map((i) => <Skeleton key={i} className="h-16 w-full" />)}
        </div>
      )}

      {resumesData && resumesData.items.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-800/20 p-6">
          <h2 className="text-sm font-semibold text-slate-300 mb-4">
            Your resumes ({resumesData.total})
          </h2>
          <div className="space-y-2">
            {resumesData.items.map((r) => (
              <button
                key={r.id}
                onClick={() => setActiveResumeId(r.id === viewId ? null : r.id)}
                className="w-full flex items-center gap-3 p-3 rounded-lg hover:bg-slate-800/60 transition-colors text-left"
              >
                <FileText className="w-4 h-4 text-slate-500 shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-white truncate">{r.original_filename}</p>
                  <p className="text-xs text-slate-500 mt-0.5">
                    v{r.version} · {r.parse_status}
                    {r.is_active && (
                      <span className="ml-2 text-emerald-400 font-medium">Active</span>
                    )}
                  </p>
                </div>
                {r.id === viewId ? (
                  <ChevronUp className="w-4 h-4 text-slate-500 shrink-0" />
                ) : (
                  <ChevronDown className="w-4 h-4 text-slate-500 shrink-0" />
                )}
              </button>
            ))}
          </div>

          {viewId && <ParsedDataViewer resumeId={viewId} />}
        </div>
      )}
    </div>
  );
}
