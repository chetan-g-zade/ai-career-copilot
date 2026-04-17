"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";

export interface SalaryRange {
  min_amount?: number;
  max_amount?: number;
  currency: string;
  period: string;
}

export interface JobData {
  id: string;
  source: string;
  title: string;
  company: string;
  location: string;
  is_remote: boolean;
  description: string;
  requirements: string;
  employment_type: string;
  experience_level: string;
  skills_required: string[];
  skills_preferred: string[];
  salary?: SalaryRange;
  apply_url: string;
  status: string;
  posted_at?: string;
}

export interface JobListParams {
  q?: string;
  location?: string;
  employment_type?: string;
  experience_level?: string;
  is_remote?: boolean;
  min_salary?: number;
  page?: number;
  page_size?: number;
}

export interface JobListResponse {
  items: JobData[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export function useJobs(params: JobListParams = {}) {
  return useQuery({
    queryKey: ["jobs", params],
    queryFn: async () => {
      const searchParams = new URLSearchParams();
      if (params.q) searchParams.set("q", params.q);
      if (params.location) searchParams.set("location", params.location);
      if (params.employment_type) searchParams.set("employment_type", params.employment_type);
      if (params.experience_level) searchParams.set("experience_level", params.experience_level);
      if (params.is_remote != null) searchParams.set("is_remote", String(params.is_remote));
      if (params.min_salary) searchParams.set("min_salary", String(params.min_salary));
      if (params.page) searchParams.set("page", String(params.page));
      if (params.page_size) searchParams.set("page_size", String(params.page_size));
      const { data } = await api.get<JobListResponse>(`/api/v1/jobs?${searchParams}`);
      return data;
    },
    placeholderData: (prev) => prev,
  });
}

export function useSyncJobs() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{
        created: number;
        updated: number;
        total_fetched: number;
        provider: string;
        duration_ms: number;
      }>("/api/v1/jobs/sync?provider=mock&limit=100");
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}
