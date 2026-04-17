"use client";

import { useCallback, useState } from "react";
import { Upload, FileText, CheckCircle, XCircle, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useUploadResume, useResume } from "@/hooks/useResume";
import { cn } from "@/lib/utils";

interface ResumeUploaderProps {
  onSuccess?: (resumeId: string) => void;
}

type UploadState =
  | { stage: "idle" }
  | { stage: "uploading" }
  | { stage: "polling"; resumeId: string }
  | { stage: "done"; resumeId: string }
  | { stage: "error"; message: string };

function PollingStatus({ resumeId }: { resumeId: string }) {
  const { data } = useResume(resumeId);
  const status = data?.parse_status;

  if (status === "completed") {
    return (
      <div className="flex items-center gap-2 text-emerald-400 text-sm font-medium">
        <CheckCircle className="w-4 h-4" />
        Resume parsed successfully
      </div>
    );
  }
  if (status === "failed") {
    return (
      <div className="flex items-center gap-2 text-red-400 text-sm font-medium">
        <XCircle className="w-4 h-4" />
        {data?.parse_error ?? "Parsing failed"}
      </div>
    );
  }
  return (
    <div className="flex items-center gap-2 text-blue-400 text-sm font-medium">
      <Loader2 className="w-4 h-4 animate-spin" />
      {status === "parsing" ? "Parsing with AI…" : "Queued for parsing…"}
    </div>
  );
}

export function ResumeUploader({ onSuccess }: ResumeUploaderProps) {
  const [state, setState] = useState<UploadState>({ stage: "idle" });
  const [dragOver, setDragOver] = useState(false);
  const { mutateAsync: upload } = useUploadResume();

  const handleFile = useCallback(
    async (file: File) => {
      const allowed = ["application/pdf", "text/plain",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"];
      if (!allowed.includes(file.type) && !file.name.match(/\.(pdf|docx|txt)$/i)) {
        setState({ stage: "error", message: "Please upload a PDF, DOCX, or TXT file." });
        return;
      }
      if (file.size > 10 * 1024 * 1024) {
        setState({ stage: "error", message: "File must be under 10MB." });
        return;
      }

      setState({ stage: "uploading" });
      try {
        const result = await upload(file);
        setState({ stage: "polling", resumeId: result.id });

        // Poll via useResume hook — transition to done when completed
        const checkDone = setInterval(() => {
          if (result.parse_status === "completed" || result.parse_status === "failed") {
            clearInterval(checkDone);
            setState({ stage: "done", resumeId: result.id });
            onSuccess?.(result.id);
          }
        }, 500);

        // Timeout after 2 minutes
        setTimeout(() => {
          clearInterval(checkDone);
          setState((s) => s.stage === "polling" ? { stage: "done", resumeId: result.id } : s);
          onSuccess?.(result.id);
        }, 120_000);
      } catch (err: unknown) {
        const axiosErr = err as { response?: { data?: { message?: string } } };
        setState({
          stage: "error",
          message: axiosErr.response?.data?.message ?? "Upload failed. Please try again.",
        });
      }
    },
    [upload, onSuccess]
  );

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      const file = e.dataTransfer.files[0];
      if (file) handleFile(file);
    },
    [handleFile]
  );

  const onInputChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (file) handleFile(file);
    },
    [handleFile]
  );

  const reset = () => setState({ stage: "idle" });
  const isLoading = state.stage === "uploading" || state.stage === "polling";

  return (
    <div className="space-y-3">
      <div
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        className={cn(
          "relative rounded-xl border-2 border-dashed transition-all duration-200 p-8 text-center",
          dragOver
            ? "border-blue-500 bg-blue-500/5"
            : "border-slate-700 hover:border-slate-600 bg-slate-800/20 hover:bg-slate-800/30",
          isLoading && "pointer-events-none opacity-60"
        )}
      >
        <input
          type="file"
          accept=".pdf,.docx,.txt"
          onChange={onInputChange}
          className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
          disabled={isLoading}
        />
        <div className="space-y-3 pointer-events-none">
          <div className="w-12 h-12 rounded-full bg-slate-800 flex items-center justify-center mx-auto">
            {state.stage === "uploading" ? (
              <Loader2 className="w-5 h-5 text-blue-400 animate-spin" />
            ) : state.stage === "done" ? (
              <CheckCircle className="w-5 h-5 text-emerald-400" />
            ) : (
              <Upload className="w-5 h-5 text-slate-400" />
            )}
          </div>
          <div>
            <p className="text-sm font-medium text-slate-300">
              {state.stage === "idle" && "Drop your resume here"}
              {state.stage === "uploading" && "Uploading…"}
              {state.stage === "polling" && "Processing…"}
              {state.stage === "done" && "Upload complete"}
              {state.stage === "error" && "Upload failed"}
            </p>
            <p className="text-xs text-slate-500 mt-1">
              PDF, DOCX, or TXT — max 10MB
            </p>
          </div>
        </div>
      </div>

      {/* Status messages */}
      {state.stage === "polling" && (
        <PollingStatus resumeId={state.resumeId} />
      )}
      {state.stage === "done" && (
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-emerald-400 text-sm">
            <CheckCircle className="w-4 h-4" />
            <span>Resume uploaded and parsed</span>
          </div>
          <Button onClick={reset} variant="ghost" className="text-xs h-7 px-2 text-slate-400">
            Upload another
          </Button>
        </div>
      )}
      {state.stage === "error" && (
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-red-400 text-sm">
            <XCircle className="w-4 h-4" />
            <span>{state.message}</span>
          </div>
          <Button onClick={reset} variant="ghost" className="text-xs h-7 px-2 text-slate-400">
            Try again
          </Button>
        </div>
      )}
    </div>
  );
}
