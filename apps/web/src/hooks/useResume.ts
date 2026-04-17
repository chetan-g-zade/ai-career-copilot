"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";

export interface ParsedSkills {
  technical: string[];
  soft: string[];
  tools: string[];
  frameworks: string[];
  certifications: string[];
}

export interface ResumeData {
  id: string;
  original_filename: string;
  file_type: string;
  file_size_bytes: number;
  parse_status: "pending" | "parsing" | "completed" | "failed";
  parse_error: string | null;
  is_active: boolean;
  version: number;
  created_at: string;
  parsed_data?: {
    personal_info: { full_name: string; email?: string; location?: string };
    summary?: string;
    skills: ParsedSkills;
    experience: Array<{
      company: string;
      title: string;
      is_current: boolean;
      start_date?: string;
      end_date?: string;
      technologies: string[];
    }>;
    education: Array<{
      institution: string;
      degree: string;
      field_of_study?: string;
    }>;
    total_years_experience?: number;
    seniority_level?: string;
  } | null;
}

export function useResumes() {
  return useQuery({
    queryKey: ["resumes"],
    queryFn: async () => {
      const { data } = await api.get<{ items: ResumeData[]; total: number }>(
        "/api/v1/resumes"
      );
      return data;
    },
  });
}

export function useResume(id: string) {
  return useQuery({
    queryKey: ["resumes", id],
    queryFn: async () => {
      const { data } = await api.get<ResumeData>(`/api/v1/resumes/${id}`);
      return data;
    },
    // Poll every 2s while parsing
    refetchInterval: (query) => {
      const status = query.state.data?.parse_status;
      if (status === "pending" || status === "parsing") return 2000;
      return false;
    },
  });
}

export function useUploadResume() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      const { data } = await api.post<ResumeData>("/api/v1/resumes/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["resumes"] });
    },
  });
}
