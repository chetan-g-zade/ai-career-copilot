"use client";

import { useState, useCallback } from "react";
import { Search, RefreshCw, Filter, X } from "lucide-react";
import { JobCard } from "@/components/app/JobCard";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useJobs, useSyncJobs } from "@/hooks/useJobs";

const LEVEL_OPTIONS = ["junior", "mid", "senior", "lead", "principal"];
const TYPE_OPTIONS = ["full_time", "part_time", "contract", "internship"];

function useDebounce<T>(value: T, delay = 400): T {
  const [debounced, setDebounced] = useState(value);
  useState(() => {
    const t = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(t);
  });
  return debounced;
}

export default function JobsPage() {
  const [search, setSearch] = useState("");
  const [level, setLevel] = useState("");
  const [type, setType] = useState("");
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [page, setPage] = useState(1);

  const debouncedSearch = useDebounce(search);

  const { data, isLoading, isFetching } = useJobs({
    q: debouncedSearch || undefined,
    experience_level: level || undefined,
    employment_type: type || undefined,
    is_remote: remoteOnly || undefined,
    page,
    page_size: 15,
  });

  const { mutateAsync: syncJobs, isPending: isSyncing } = useSyncJobs();

  const clearFilters = useCallback(() => {
    setSearch("");
    setLevel("");
    setType("");
    setRemoteOnly(false);
    setPage(1);
  }, []);

  const hasFilters = search || level || type || remoteOnly;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Jobs</h1>
          <p className="text-slate-400 mt-1">
            {data ? `${data.total.toLocaleString()} active listings` : "Browse job listings"}
          </p>
        </div>
        <Button
          onClick={() => syncJobs()}
          disabled={isSyncing}
          variant="outline"
          className="border-slate-700 text-slate-300 hover:text-white hover:border-slate-600 shrink-0"
        >
          <RefreshCw className={`w-4 h-4 mr-2 ${isSyncing ? "animate-spin" : ""}`} />
          Sync Jobs
        </Button>
      </div>

      {/* Search + filters */}
      <div className="space-y-3">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
          <Input
            placeholder="Search by title, company, or skill…"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            className="pl-9 bg-slate-800 border-slate-700 text-white placeholder:text-slate-500"
          />
        </div>

        <div className="flex flex-wrap gap-2 items-center">
          <Filter className="w-3.5 h-3.5 text-slate-500" />
          {LEVEL_OPTIONS.map((opt) => (
            <button
              key={opt}
              onClick={() => { setLevel(level === opt ? "" : opt); setPage(1); }}
              className={`text-xs px-3 py-1.5 rounded-full border transition-colors font-medium ${
                level === opt
                  ? "bg-blue-600 border-blue-600 text-white"
                  : "border-slate-700 text-slate-400 hover:border-slate-600 hover:text-slate-300"
              }`}
            >
              {opt.charAt(0).toUpperCase() + opt.slice(1)}
            </button>
          ))}
          <span className="w-px h-4 bg-slate-700" />
          {TYPE_OPTIONS.map((opt) => (
            <button
              key={opt}
              onClick={() => { setType(type === opt ? "" : opt); setPage(1); }}
              className={`text-xs px-3 py-1.5 rounded-full border transition-colors font-medium ${
                type === opt
                  ? "bg-blue-600 border-blue-600 text-white"
                  : "border-slate-700 text-slate-400 hover:border-slate-600 hover:text-slate-300"
              }`}
            >
              {opt.replace("_", " ").replace(/\b\w/g, (c) => c.toUpperCase())}
            </button>
          ))}
          <button
            onClick={() => { setRemoteOnly(!remoteOnly); setPage(1); }}
            className={`text-xs px-3 py-1.5 rounded-full border transition-colors font-medium ${
              remoteOnly
                ? "bg-blue-600 border-blue-600 text-white"
                : "border-slate-700 text-slate-400 hover:border-slate-600 hover:text-slate-300"
            }`}
          >
            Remote only
          </button>
          {hasFilters && (
            <button
              onClick={clearFilters}
              className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-300"
            >
              <X className="w-3 h-3" /> Clear
            </button>
          )}
        </div>
      </div>

      {/* Results */}
      <div className={`space-y-3 transition-opacity ${isFetching ? "opacity-60" : ""}`}>
        {isLoading && [...Array(5)].map((_, i) => (
          <Skeleton key={i} className="h-40 w-full" />
        ))}
        {!isLoading && data?.items.length === 0 && (
          <div className="rounded-xl border border-slate-800 bg-slate-800/20 p-10 text-center">
            <p className="text-slate-400 text-sm">
              No jobs found{hasFilters ? " matching your filters" : ""}. Try syncing jobs first.
            </p>
            {hasFilters && (
              <button onClick={clearFilters} className="text-blue-400 text-sm mt-2 hover:underline">
                Clear filters
              </button>
            )}
          </div>
        )}
        {data?.items.map((job) => <JobCard key={job.id} job={job} />)}
      </div>

      {/* Pagination */}
      {data && data.pages > 1 && (
        <div className="flex items-center justify-between pt-2">
          <p className="text-sm text-slate-500">
            Page {data.page} of {data.pages}
          </p>
          <div className="flex gap-2">
            <Button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page === 1 || isFetching}
              variant="outline"
              className="border-slate-700 text-slate-300 hover:text-white"
            >
              Previous
            </Button>
            <Button
              onClick={() => setPage((p) => Math.min(data.pages, p + 1))}
              disabled={page >= data.pages || isFetching}
              variant="outline"
              className="border-slate-700 text-slate-300 hover:text-white"
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
