"use client";

import { useEffect } from "react";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("Global error:", error);
  }, [error]);

  return (
    <html>
      <body className="min-h-screen bg-slate-950 flex items-center justify-center text-center px-4">
        <div className="space-y-4">
          <h1 className="text-2xl font-bold text-white">Application Error</h1>
          <p className="text-slate-400 max-w-sm mx-auto text-sm">
            A critical error occurred. Please refresh the page.
          </p>
          <button
            onClick={reset}
            className="bg-blue-600 hover:bg-blue-500 text-white font-medium px-5 py-2.5 rounded-lg transition-colors text-sm"
          >
            Refresh
          </button>
        </div>
      </body>
    </html>
  );
}
