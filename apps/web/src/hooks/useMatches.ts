"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";

export interface ScoreBreakdown {
  skills_match: number;
  experience_match: number;
  education_match: number;
  seniority_match: number;
  location_match: number;
}

export interface MatchScore {
  overall_score: number;
  grade: string;
  recommendation: string;
  score_breakdown: ScoreBreakdown;
  matching_skills: string[];
  missing_skills: string[];
  bonus_skills: string[];
  strengths: string[];
  gaps: string[];
  ai_summary: string;
  application_advice: string;
}

export interface MatchData {
  id: string;
  job_id: string;
  resume_id?: string;
  overall_score: number;
  grade: string;
  recommendation: string;
  score: MatchScore;
  job_title: string;
  job_company: string;
  job_location: string;
  job_is_remote: boolean;
  job_apply_url: string;
  job_experience_level: string;
  job_employment_type: string;
  job_salary_min?: number;
  job_salary_max?: number;
  scored_at: string;
}

export interface MatchListResponse {
  items: MatchData[];
  total: number;
  resume_id?: string;
}

export interface RunMatchResponse {
  scored: number;
  skipped: number;
  top_score?: number;
  resume_id: string;
  duration_ms: number;
}

export interface LearningResource {
  type: string;
  title: string;
  provider: string;
  url?: string;
  estimated_hours?: number;
  is_free: boolean;
}

export interface CriticalGap {
  skill: string;
  importance: string;
  current_level: string;
  target_level: string;
  learning_resources: LearningResource[];
}

export interface LearningPhase {
  phase: number;
  title: string;
  duration_weeks: number;
  focus_areas: string[];
  milestone: string;
}

export interface SkillGapData {
  match_id: string;
  job_id: string;
  job_title: string;
  job_company: string;
  overall_score: number;
  cached: boolean;
  analysis: {
    gap_severity: string;
    readiness_estimate: string;
    critical_gaps: CriticalGap[];
    learning_path: LearningPhase[];
    quick_wins: string[];
    resume_improvements: string[];
    overall_advice: string;
  };
}

export function useMatches(params: { min_score?: number; page?: number; page_size?: number } = {}) {
  return useQuery({
    queryKey: ["matches", params],
    queryFn: async () => {
      const sp = new URLSearchParams();
      if (params.min_score) sp.set("min_score", String(params.min_score));
      if (params.page) sp.set("page", String(params.page));
      if (params.page_size) sp.set("page_size", String(params.page_size));
      const { data } = await api.get<MatchListResponse>(`/api/v1/matches?${sp}`);
      return data;
    },
  });
}

export function useRunMatching() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<RunMatchResponse>("/api/v1/matches/run");
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["matches"] });
    },
  });
}

export function useSkillGap(matchId: string) {
  return useQuery({
    queryKey: ["skill-gap", matchId],
    queryFn: async () => {
      const { data } = await api.get<SkillGapData>(
        `/api/v1/matches/${matchId}/skill-gap`
      );
      return data;
    },
    staleTime: 60 * 60 * 1000, // 1 hour — mirrors Redis TTL
  });
}
