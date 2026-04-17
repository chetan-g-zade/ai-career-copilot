"use client";

import Link from "next/link";
import { ArrowRight, Upload, RefreshCw, Star } from "lucide-react";
import { useAuthStore } from "@/stores/auth";
import { useResumes } from "@/hooks/useResume";
import { useMatches, useRunMatching } from "@/hooks/useMatches";
import { useJobs } from "@/hooks/useJobs";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

function StatCard({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-800/30 p-5">
      <p className="text-sm text-slate-400">{label}</p>
      <p className="text-3xl font-bold text-white mt-1">{value}</p>
      {sub && <p className="text-xs text-slate-500 mt-1">{sub}</p>}
    </div>
  );
}

export default function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  const { data: resumesData } = useResumes();
  const { data: matchesData } = useMatches({ page_size: 50 });
  const { data: jobsData } = useJobs({ page_size: 1 });
  const { mutateAsync: runMatching, isPending: isScoring } = useRunMatching();

  const activeResume = resumesData?.items.find((r) => r.is_active);
  const topScore = matchesData?.items[0]?.overall_score;
  const matchCount = matchesData?.total ?? 0;
  const jobCount = jobsData?.total ?? 0;

  return (
    <div className="space-y-8">
      {/* Greeting */}
      <div>
        <h1 className="text-2xl font-bold text-white">
          Welcome back{user?.full_name ? `, ${user.full_name.split(" ")[0]}` : ""}
        </h1>
        <p className="text-slate-400 mt-1">
          Your AI-powered career dashboard.
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard
          label="Active Matches"
          value={matchCount > 0 ? matchCount : "—"}
          sub={topScore != null ? `Top score: ${topScore}/100` : undefined}
        />
        <StatCard
          label="Jobs Available"
          value={jobCount > 0 ? jobCount.toLocaleString() : "—"}
        />
        <StatCard
          label="Resume"
          value={activeResume ? "Active" : "None"}
          sub={activeResume?.original_filename}
        />
      </div>

      {/* Quick actions */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Link
          href="/dashboard/resume"
          className="rounded-xl border border-slate-800 bg-slate-800/20 hover:bg-slate-800/50 hover:border-slate-700 p-5 transition-all group flex items-center justify-between"
        >
          <div>
            <div className="w-8 h-8 rounded-lg bg-blue-500/15 flex items-center justify-center mb-3">
              <Upload className="w-4 h-4 text-blue-400" />
            </div>
            <p className="font-medium text-white text-sm">Upload Resume</p>
            <p className="text-xs text-slate-500 mt-0.5">
              {activeResume ? "Update your resume" : "Get started"}
            </p>
          </div>
          <ArrowRight className="w-4 h-4 text-slate-600 group-hover:text-slate-400 transition-colors" />
        </Link>

        <button
          onClick={() => runMatching()}
          disabled={isScoring || !activeResume}
          className="rounded-xl border border-slate-800 bg-slate-800/20 hover:bg-slate-800/50 hover:border-slate-700 disabled:opacity-40 disabled:cursor-not-allowed p-5 transition-all group flex items-center justify-between text-left"
        >
          <div>
            <div className="w-8 h-8 rounded-lg bg-emerald-500/15 flex items-center justify-center mb-3">
              <RefreshCw className={`w-4 h-4 text-emerald-400 ${isScoring ? "animate-spin" : ""}`} />
            </div>
            <p className="font-medium text-white text-sm">Run Matching</p>
            <p className="text-xs text-slate-500 mt-0.5">
              {isScoring ? "Scoring jobs…" : "Score all jobs with AI"}
            </p>
          </div>
          <ArrowRight className="w-4 h-4 text-slate-600 group-hover:text-slate-400 transition-colors" />
        </button>

        <Link
          href="/dashboard/matches"
          className="rounded-xl border border-slate-800 bg-slate-800/20 hover:bg-slate-800/50 hover:border-slate-700 p-5 transition-all group flex items-center justify-between"
        >
          <div>
            <div className="w-8 h-8 rounded-lg bg-amber-500/15 flex items-center justify-center mb-3">
              <Star className="w-4 h-4 text-amber-400" />
            </div>
            <p className="font-medium text-white text-sm">View Matches</p>
            <p className="text-xs text-slate-500 mt-0.5">
              {matchCount > 0 ? `${matchCount} ranked results` : "No matches yet"}
            </p>
          </div>
          <ArrowRight className="w-4 h-4 text-slate-600 group-hover:text-slate-400 transition-colors" />
        </Link>
      </div>
    </div>
  );
}
