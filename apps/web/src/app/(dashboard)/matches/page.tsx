"use client";

import { useState } from "react";
import { RefreshCw, SlidersHorizontal } from "lucide-react";
import { MatchCard } from "@/components/app/MatchCard";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { useMatches, useRunMatching } from "@/hooks/useMatches";

export default function MatchesPage() {
  const [minScore, setMinScore] = useState(0);
  const { data, isLoading } = useMatches({ min_score: minScore, page_size: 50 });
  const { mutateAsync: runMatching, isPending, data: runResult } = useRunMatching();

  const scoreFilters = [
    { label: "All", value: 0 },
    { label: "60+", value: 60 },
    { label: "70+", value: 70 },
    { label: "80+", value: 80 },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Matches</h1>
          <p className="text-slate-400 mt-1">
            {data
              ? `${data.total} jobs ranked by AI fit score`
              : "Run matching to score jobs against your resume"}
          </p>
        </div>
        <Button
          onClick={() => runMatching()}
          disabled={isPending}
          className="bg-blue-600 hover:bg-blue-500 shrink-0"
        >
          <RefreshCw className={`w-4 h-4 mr-2 ${isPending ? "animate-spin" : ""}`} />
          {isPending ? "Scoring…" : "Run Matching"}
        </Button>
      </div>

      {/* Run result banner */}
      {runResult && !isPending && (
        <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/20 px-5 py-3 flex items-center gap-3 text-sm text-emerald-400">
          <span className="font-semibold">✓ Scoring complete</span>
          <span className="text-emerald-500/60">·</span>
          <span>{runResult.scored} jobs scored</span>
          {runResult.top_score && (
            <>
              <span className="text-emerald-500/60">·</span>
              <span>Top score: {runResult.top_score}</span>
            </>
          )}
          <span className="text-emerald-500/60">·</span>
          <span>{(runResult.duration_ms / 1000).toFixed(1)}s</span>
        </div>
      )}

      {/* Score filter */}
      {data && data.total > 0 && (
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="w-3.5 h-3.5 text-slate-500" />
          {scoreFilters.map(({ label, value }) => (
            <button
              key={value}
              onClick={() => setMinScore(value)}
              className={`text-xs px-3 py-1.5 rounded-full border transition-colors font-medium ${
                minScore === value
                  ? "bg-blue-600 border-blue-600 text-white"
                  : "border-slate-700 text-slate-400 hover:border-slate-600 hover:text-slate-300"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      )}

      {/* Match list */}
      <div className="space-y-3">
        {isLoading && [...Array(4)].map((_, i) => (
          <Skeleton key={i} className="h-48 w-full" />
        ))}

        {!isLoading && (!data || data.items.length === 0) && (
          <div className="rounded-xl border border-slate-800 bg-slate-800/20 p-12 text-center">
            <p className="text-slate-300 font-medium mb-2">No matches yet</p>
            <p className="text-slate-500 text-sm mb-6">
              Upload your resume and sync jobs, then click &quot;Run Matching&quot; to score all listings.
            </p>
            <Button
              onClick={() => runMatching()}
              disabled={isPending}
              className="bg-blue-600 hover:bg-blue-500"
            >
              <RefreshCw className={`w-4 h-4 mr-2 ${isPending ? "animate-spin" : ""}`} />
              Run Matching
            </Button>
          </div>
        )}

        {data?.items.map((match) => (
          <MatchCard key={match.id} match={match} />
        ))}
      </div>
    </div>
  );
}
