"use client";

import * as React from "react";
import {
  getEvaluationResults,
  getEvaluationStatus,
  startEvaluation,
  type EvaluationJobStatus,
} from "@/lib/api";

interface MiraclResult {
  dataset?: string;
  evaluation_type?: string;
  retrieval_method?: string;
  total_dataset_queries?: number;
  evaluated_queries?: number;
  skipped_queries?: number;
  total_candidate_passages?: number;
  metrics?: {
    recall_at_5?: number;
    ndcg_at_5?: number;
    recall_at_10?: number;
    ndcg_at_10?: number;
    mrr?: number;
    "recall@5"?: number;
    "ndcg@5"?: number;
    "recall@10"?: number;
    "ndcg@10"?: number;
  };
  limitations?: string[];
}

const statusStyles: Record<string, string> = {
  idle: "text-zinc-400",
  queued: "text-yellow-400",
  running: "text-blue-400",
  completed: "text-emerald-400",
  failed: "text-red-400",
};

function formatPercent(value?: number) {
  if (value === undefined) return "—";
  return `${(value * 100).toFixed(2)}%`;
}

export default function EvaluationPanel() {
  const [status, setStatus] = React.useState<EvaluationJobStatus>("idle");

  const [taskId, setTaskId] = React.useState<string | null>(null);
  const [result, setResult] = React.useState<MiraclResult | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [starting, setStarting] = React.useState(false);

  const loadResults = React.useCallback(async () => {
    const response = await getEvaluationResults();

    if (response.status === "success") {
      const miracl = response.results.miracl_hindi as MiraclResult | undefined;

      setResult(miracl ?? null);
    }
  }, []);

  // Load the previous benchmark result and current job status.
  React.useEffect(() => {
    let active = true;

    async function initialize() {
      try {
        const [statusResponse] = await Promise.all([
          getEvaluationStatus(),
          loadResults(),
        ]);

        if (!active) return;

        setStatus(statusResponse.status);
        setTaskId(statusResponse.task_id);

        if (statusResponse.error) {
          setError(statusResponse.error);
        }
      } catch (err) {
        if (!active) return;

        setError(
          err instanceof Error
            ? err.message
            : "Unable to load evaluation data.",
        );
      }
    }

    void initialize();

    return () => {
      active = false;
    };
  }, [loadResults]);

  // Poll while an evaluation is queued or running.
  React.useEffect(() => {
    if (status !== "queued" && status !== "running") return;

    const interval = window.setInterval(async () => {
      try {
        const current = await getEvaluationStatus();

        setStatus(current.status);
        setTaskId(current.task_id);

        if (current.status === "completed") {
          window.clearInterval(interval);
          setError(null);
          await loadResults();
        }

        if (current.status === "failed") {
          window.clearInterval(interval);
          setError(current.error || "Evaluation failed.");
        }
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Unable to check evaluation status.",
        );
      }
    }, 2000);

    return () => window.clearInterval(interval);
  }, [status, loadResults]);

  const handleRunEvaluation = async () => {
    if (starting || status === "queued" || status === "running") return;

    setStarting(true);
    setError(null);

    try {
      const response = await startEvaluation("miracl");

      setTaskId(response.task_id);
      setStatus("queued");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to start evaluation.",
      );
    } finally {
      setStarting(false);
    }
  };

  const metrics = result?.metrics;

  const metricItems = [
    {
      label: "Recall@5",
      value: formatPercent(metrics?.["recall@5"] ?? metrics?.recall_at_5),
    },
    {
      label: "nDCG@5",
      value: formatPercent(metrics?.["ndcg@5"] ?? metrics?.ndcg_at_5),
    },
    {
      label: "Recall@10",
      value: formatPercent(metrics?.["recall@10"] ?? metrics?.recall_at_10),
    },
    {
      label: "nDCG@10",
      value: formatPercent(metrics?.["ndcg@10"] ?? metrics?.ndcg_at_10),
    },
    {
      label: "MRR",
      value: formatPercent(metrics?.mrr),
    },
  ];

  return (
    <section className="w-full rounded-xl border border-zinc-800 bg-zinc-900 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-zinc-100">
            Evaluation & Benchmarks
          </h2>

          <p className="mt-1 text-xs text-zinc-400">
            Run and inspect HALORA's benchmark evaluations.
          </p>
        </div>

        <span
          className={`text-xs font-semibold capitalize ${
            statusStyles[status] ?? "text-zinc-400"
          }`}
        >
          {status}
        </span>
      </div>

      <div className="mt-4 rounded-lg border border-zinc-800 bg-zinc-950/50 p-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm font-medium text-zinc-200">
              MIRACL — Hindi Dev
            </p>

            <p className="mt-1 text-xs text-zinc-500">
              Candidate-passage retrieval evaluation
            </p>
          </div>

          <button
            type="button"
            onClick={() => void handleRunEvaluation()}
            disabled={starting || status === "queued" || status === "running"}
            className="rounded-lg bg-blue-600 px-3 py-2 text-xs font-medium text-white transition-colors hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {starting
              ? "Starting..."
              : status === "queued" || status === "running"
                ? "Evaluation running..."
                : "Run evaluation"}
          </button>
        </div>

        {taskId && (
          <p className="mt-3 break-all text-[11px] text-zinc-600">
            Task ID: {taskId}
          </p>
        )}
      </div>

      {error && (
        <div className="mt-3 rounded-lg border border-red-900/50 bg-red-950/20 p-3 text-xs text-red-400">
          {error}
        </div>
      )}

      {status === "running" || status === "queued" ? (
        <p className="mt-4 text-xs text-blue-400">
          Evaluation is in progress. Results will refresh automatically.
        </p>
      ) : null}

      {result && (
        <div className="mt-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-semibold text-zinc-300">
              Latest benchmark results
            </p>

            <span className="text-[11px] text-zinc-500">
              {result.evaluated_queries ?? 0} queries evaluated
            </span>
          </div>

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            {metricItems.map((item) => (
              <div
                key={item.label}
                className="rounded-lg border border-zinc-800 bg-zinc-950/50 p-3"
              >
                <p className="text-xs text-zinc-500">{item.label}</p>
                <p className="mt-1 text-lg font-semibold text-zinc-100">
                  {item.value}
                </p>
              </div>
            ))}
          </div>

          <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
            <div className="rounded-lg bg-zinc-950/50 p-3">
              <p className="text-zinc-500">Total queries</p>
              <p className="mt-1 font-semibold text-zinc-200">
                {result.total_dataset_queries ?? "—"}
              </p>
            </div>

            <div className="rounded-lg bg-zinc-950/50 p-3">
              <p className="text-zinc-500">Candidate passages</p>
              <p className="mt-1 font-semibold text-zinc-200">
                {result.total_candidate_passages ?? "—"}
              </p>
            </div>
          </div>

          <div className="mt-3 rounded-lg border border-zinc-800 bg-zinc-950/50 p-3">
            <p className="text-xs font-semibold text-zinc-300">
              Evaluation methodology
            </p>

            <p className="mt-1 text-xs leading-5 text-zinc-400">
              {result.retrieval_method || "TF-IDF character n-grams"}
              {" · "}
              {result.evaluation_type || "Candidate-passage ranking"}
            </p>
          </div>

          {result.limitations && result.limitations.length > 0 && (
            <div className="mt-3">
              <p className="text-xs font-semibold text-zinc-400">Limitations</p>

              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs leading-5 text-zinc-500">
                {result.limitations.map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {!result && status !== "queued" && status !== "running" && (
        <p className="mt-4 text-xs text-zinc-500">
          No benchmark results are available yet. Run the evaluation to generate
          results.
        </p>
      )}
    </section>
  );
}
