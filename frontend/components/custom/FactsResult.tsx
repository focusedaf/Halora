import type { GeneralFactVerificationResponse } from "@/lib/api";

interface FactsResultProps {
  result: GeneralFactVerificationResponse;
}

const statusStyles: Record<string, string> = {
  supported: "text-emerald-400",
  partially_supported: "text-yellow-400",
  contradicted: "text-red-400",
  unsupported: "text-orange-400",
  insufficient_evidence: "text-zinc-400",
  error: "text-red-400",
};

const formatStatus = (status?: string) => {
  if (!status) return "Unknown";

  return status.replaceAll("_", " ");
};

const FactsResult = ({ result }: FactsResultProps) => {
  const claims = Array.isArray(result.results) ? result.results : [];
  const summary = result.summary ?? {};

  const summaryItems = [
    {
      label: "Supported",
      count: summary.supported,
      color: "text-emerald-400",
    },
    {
      label: "Partially supported",
      count: summary.partially_supported,
      color: "text-yellow-400",
    },
    {
      label: "Contradicted",
      count: summary.contradicted,
      color: "text-red-400",
    },
    {
      label: "Unsupported",
      count: summary.unsupported,
      color: "text-orange-400",
    },
    {
      label: "Insufficient evidence",
      count: summary.insufficient_evidence,
      color: "text-zinc-400",
    },
    {
      label: "Errors",
      count: summary.error,
      color: "text-red-400",
    },
  ];

  return (
    <div className="w-full rounded-xl border border-zinc-800 bg-zinc-900 p-4">
      {/* Header */}
      <div className="mb-4">
        <h3 className="text-sm font-semibold text-zinc-100">
          General Factual Verification
        </h3>

        <p className="mt-1 text-xs text-zinc-400">
          {result.total_claims ?? claims.length} factual claims identified
        </p>

        <p className="mt-1 text-xs text-zinc-400">
          Analysis status:{" "}
          <span
            className={
              result.status === "error"
                ? "font-medium text-red-400"
                : "font-medium text-emerald-400"
            }
          >
            {formatStatus(result.status)}
          </span>
        </p>
      </div>

      {/* Overall error */}
      {result.status === "error" && (
        <div className="mb-4 rounded-lg border border-red-900/50 bg-red-950/20 p-3">
          <p className="text-sm font-medium text-red-400">
            Verification could not be completed
          </p>

          <p className="mt-1 text-xs leading-5 text-zinc-400">
            One or more verification stages failed. Claims without successful
            evidence-based verification should not be treated as verified.
          </p>
        </div>
      )}

      {/* Summary */}
      {claims.length > 0 && (
        <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-3">
          {summaryItems.map((item) => (
            <div
              key={item.label}
              className="rounded-lg border border-zinc-800 bg-zinc-950/50 p-3"
            >
              <p className="text-xs text-zinc-400">{item.label}</p>

              <p className={`mt-1 text-lg font-semibold ${item.color}`}>
                {item.count ?? 0}
              </p>
            </div>
          ))}
        </div>
      )}

      {/* Claims */}
      {claims.length === 0 ? (
        <p className="text-sm text-zinc-400">
          No factual claims were identified in this response.
        </p>
      ) : (
        <div className="space-y-3">
          {claims.map((item, index) => {
            const evidence = item.evidence;
            const verification = item.verification;

            const classification = verification?.classification ?? "error";

            const sources = evidence?.sources?.length
              ? evidence.sources
              : (verification?.sources ?? []);

            return (
              <div
                key={item.id ?? index}
                className="rounded-lg border border-zinc-800 bg-zinc-950/50 p-3"
              >
                {/* Claim and classification */}
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <p className="text-sm font-medium leading-6 text-zinc-100">
                    {index + 1}. {item.claim}
                  </p>

                  <span
                    className={`shrink-0 text-xs font-semibold capitalize ${
                      statusStyles[classification] ?? "text-zinc-400"
                    }`}
                  >
                    {formatStatus(classification)}
                  </span>
                </div>

                {item.category && (
                  <p className="mt-1 text-xs text-zinc-500">
                    Category: {item.category}
                  </p>
                )}

                {/* Confidence */}
                {verification?.confidence !== undefined && (
                  <div className="mt-3">
                    <div className="flex items-center justify-between">
                      <p className="text-xs text-zinc-400">
                        Classification confidence
                      </p>

                      <p className="text-xs font-semibold text-zinc-200">
                        {verification.confidence}%
                      </p>
                    </div>

                    <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-zinc-800">
                      <div
                        className="h-full rounded-full bg-blue-500"
                        style={{
                          width: `${verification.confidence}%`,
                        }}
                      />
                    </div>
                  </div>
                )}

                {/* Reasoning */}
                {verification?.reasoning && (
                  <div className="mt-3">
                    <p className="text-xs font-semibold text-zinc-300">
                      Verification reasoning
                    </p>

                    <p className="mt-1 text-xs leading-5 text-zinc-400">
                      {verification.reasoning}
                    </p>
                  </div>
                )}

                {/* Supporting evidence */}
                {verification?.supporting_evidence &&
                  verification.supporting_evidence.length > 0 && (
                    <div className="mt-3">
                      <p className="text-xs font-semibold text-emerald-400">
                        Supporting evidence
                      </p>

                      <ul className="mt-2 list-disc space-y-1 pl-5 text-xs leading-5 text-zinc-400">
                        {verification.supporting_evidence.map(
                          (evidenceItem, evidenceIndex) => (
                            <li key={evidenceIndex}>{evidenceItem}</li>
                          ),
                        )}
                      </ul>
                    </div>
                  )}

                {/* Contradicting evidence */}
                {verification?.contradicting_evidence &&
                  verification.contradicting_evidence.length > 0 && (
                    <div className="mt-3">
                      <p className="text-xs font-semibold text-red-400">
                        Contradicting evidence
                      </p>

                      <ul className="mt-2 list-disc space-y-1 pl-5 text-xs leading-5 text-zinc-400">
                        {verification.contradicting_evidence.map(
                          (evidenceItem, evidenceIndex) => (
                            <li key={evidenceIndex}>{evidenceItem}</li>
                          ),
                        )}
                      </ul>
                    </div>
                  )}

                {/* Retrieved evidence */}
                <div className="mt-3 rounded-lg bg-zinc-900 p-3">
                  <p className="text-xs font-semibold text-zinc-300">
                    Evidence retrieval
                  </p>

                  <p
                    className={`mt-1 text-xs capitalize ${
                      evidence?.status === "success"
                        ? "text-emerald-400"
                        : evidence?.status === "error"
                          ? "text-red-400"
                          : "text-yellow-400"
                    }`}
                  >
                    {formatStatus(evidence?.status)}
                  </p>

                  {evidence?.evidence_text && (
                    <p className="mt-2 whitespace-pre-wrap text-xs leading-5 text-zinc-400">
                      {evidence.evidence_text}
                    </p>
                  )}

                  {evidence?.message && (
                    <p className="mt-2 text-xs leading-5 text-zinc-400">
                      {evidence.message}
                    </p>
                  )}

                  {/* Sources */}
                  {sources.length > 0 && (
                    <div className="mt-3">
                      <p className="mb-2 text-xs font-semibold text-zinc-300">
                        Retrieved sources ({sources.length})
                      </p>

                      <div className="space-y-2">
                        {sources.map((source, sourceIndex) => (
                          <div key={sourceIndex}>
                            {source.url ? (
                              <a
                                href={source.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="break-all text-xs text-blue-400 hover:underline"
                              >
                                {source.title || source.url}
                              </a>
                            ) : (
                              <p className="text-xs text-zinc-400">
                                {source.title || "Untitled source"}
                              </p>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Limitations */}
      {result.limitations && result.limitations.length > 0 && (
        <div className="mt-4 border-t border-zinc-800 pt-3">
          <p className="text-xs font-semibold text-zinc-300">
            Verification limitations
          </p>

          <ul className="mt-2 list-disc space-y-1 pl-5 text-xs leading-5 text-zinc-500">
            {result.limitations.map((limitation, index) => (
              <li key={index}>{limitation}</li>
            ))}
          </ul>
        </div>
      )}

      <p className="mt-3 text-[11px] leading-5 text-zinc-500">
        Unsupported does not necessarily mean false. Classifications depend on
        the retrieved evidence and its availability.
      </p>
    </div>
  );
};

export default FactsResult;
