"use client";

import type {
  GeneralFactVerificationResponse,
  UrlHealthBatchResponse,
  VerificationResponse,
} from "@/lib/api";

import type { BehavioralConsistencyData } from "./BehavioralConsistencyResult";

interface VerificationOverviewProps {
  behavioralConsistency?: BehavioralConsistencyData;
  factualVerification?: GeneralFactVerificationResponse;
  verification?: VerificationResponse;
  urlHealth?: UrlHealthBatchResponse | null;
}

interface PipelineCardProps {
  title: string;
  description: string;
  status: string;
  count: string;
  statusColor?: string;
}

function formatStatus(status?: string) {
  if (!status) return "Not run";

  return status.replaceAll("_", " ").replaceAll("-", " ");
}

function PipelineCard({
  title,
  description,
  status,
  count,
  statusColor = "text-zinc-300",
}: PipelineCardProps) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-950/50 p-3">
      <div className="flex items-start justify-between gap-2">
        <h4 className="text-sm font-medium text-zinc-200">{title}</h4>
        <span
          className={`shrink-0 text-xs font-medium capitalize ${statusColor}`}
        >
          {formatStatus(status)}
        </span>
      </div>

      <p className="mt-1 text-xs leading-5 text-zinc-500">{description}</p>

      <p className="mt-3 text-xs text-zinc-400">{count}</p>
    </div>
  );
}

export default function VerificationOverview({
  behavioralConsistency,
  factualVerification,
  verification,
  urlHealth,
}: VerificationOverviewProps) {
  const behavioralStatus = behavioralConsistency
    ? behavioralConsistency.status === "error"
      ? "Error"
      : (behavioralConsistency.classification ?? "Analyzed")
    : "Not run";

  const factsStatus = factualVerification
    ? (factualVerification.status ?? "Completed")
    : "Not run";

  const citationStatus = verification
    ? (verification.status ?? "Completed")
    : "Not run";

  const urlStatus = urlHealth ? (urlHealth.status ?? "Completed") : "Not run";

  const pipelines = [
    {
      title: "Behavioral Consistency",
      description: "Checks consistency across generated responses.",
      status: behavioralStatus,
      count: behavioralConsistency
        ? behavioralConsistency.consistency_score !== undefined
          ? `Consistency score: ${behavioralConsistency.consistency_score}%`
          : "Analysis completed"
        : "Not executed",
      statusColor: behavioralConsistency
        ? behavioralConsistency.status === "error"
          ? "text-red-400"
          : "text-blue-400"
        : "text-zinc-500",
    },
    {
      title: "Factual Verification",
      description: "Checks factual claims against retrieved evidence.",
      status: factsStatus,
      count: factualVerification
        ? `${factualVerification.total_claims ?? factualVerification.results?.length ?? 0} claims identified`
        : "Not executed",
      statusColor: factualVerification
        ? factualVerification.status === "error"
          ? "text-red-400"
          : "text-blue-400"
        : "text-zinc-500",
    },
    {
      title: "Citation Verification",
      description: "Checks cited claims and their academic references.",
      status: citationStatus,
      count: verification
        ? `${verification.total_cited_claims ?? verification.results?.length ?? 0} cited claims checked`
        : "Not executed",
      statusColor: verification
        ? verification.status === "error"
          ? "text-red-400"
          : "text-blue-400"
        : "text-zinc-500",
    },
    {
      title: "URL Health",
      description: "Checks URL accessibility and link health.",
      status: urlStatus,
      count: urlHealth
        ? `${urlHealth.total ?? urlHealth.results?.length ?? 0} URLs checked`
        : "Not executed",
      statusColor: urlHealth
        ? urlHealth.status === "error"
          ? "text-red-400"
          : "text-blue-400"
        : "text-zinc-500",
    },
  ];

  const executedCount = [
    behavioralConsistency,
    factualVerification,
    verification,
    urlHealth,
  ].filter(Boolean).length;

  return (
    <section className="w-full rounded-2xl border border-zinc-800 bg-zinc-900 p-4">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-zinc-100">
            HALORA Verification Overview
          </h3>
          <p className="mt-1 text-xs text-zinc-500">
            Summary of the verification pipelines for this response
          </p>
        </div>

        <span className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1 text-xs text-zinc-300">
          {executedCount}/4 pipelines executed
        </span>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {pipelines.map((pipeline) => (
          <PipelineCard key={pipeline.title} {...pipeline} />
        ))}
      </div>

      <p className="mt-3 text-[11px] leading-5 text-zinc-500">
        A completed verification pipeline does not necessarily mean that all
        claims are supported. Review the detailed results for individual
        classifications and evidence.
      </p>
    </section>
  );
}
