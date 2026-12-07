"use client";

export interface BehavioralConsistencyData {
  status?: string;
  consistency_score?: number;
  classification?: string;
  reasoning?: string;
  agreements?: string[];
  contradictions?: string[];
  differences?: string[];
  [key: string]: unknown;
}

interface BehavioralConsistencyResultProps {
  result: BehavioralConsistencyData;
}

function formatLabel(value?: string) {
  if (!value) return "Unavailable";

  return value.replaceAll("_", " ").replaceAll("-", " ");
}

const BehavioralConsistencyResult = ({
  result,
}: BehavioralConsistencyResultProps) => {
  const isError = result.status === "error";
  const score = result.consistency_score;

  const sections = [
    {
      title: "Agreements",
      items: result.agreements ?? [],
      color: "text-emerald-400",
      empty: "No agreements were reported.",
    },
    {
      title: "Contradictions",
      items: result.contradictions ?? [],
      color: "text-red-400",
      empty: "No contradictions were reported.",
    },
    {
      title: "Differences",
      items: result.differences ?? [],
      color: "text-yellow-400",
      empty: "No additional differences were reported.",
    },
  ];

  return (
    <div className="w-full overflow-hidden rounded-2xl border border-zinc-800 bg-zinc-900">
      <div className="border-b border-zinc-800 px-4 py-3">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-zinc-100">
              Behavioral Consistency Analysis
            </h3>
            <p className="mt-1 text-xs text-zinc-500">
              Response consistency and agreement analysis
            </p>
          </div>

          <span
            className={`shrink-0 rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1 text-xs capitalize ${
              isError ? "text-red-400" : "text-zinc-300"
            }`}
          >
            {isError ? "Error" : formatLabel(result.status ?? "completed")}
          </span>
        </div>
      </div>

      {isError ? (
        <div className="p-4">
          <p className="text-sm font-medium text-red-400">
            Behavioral analysis could not be completed.
          </p>
          {result.reasoning && (
            <p className="mt-2 text-xs leading-5 text-zinc-400">
              {result.reasoning}
            </p>
          )}
        </div>
      ) : (
        <div className="space-y-4 p-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-zinc-800 bg-zinc-950/60 p-3">
              <p className="text-xs text-zinc-500">Consistency score</p>
              <p className="mt-1 text-2xl font-semibold text-zinc-100">
                {score !== undefined ? `${score}%` : "N/A"}
              </p>

              {score !== undefined && (
                <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-zinc-800">
                  <div
                    className="h-full rounded-full bg-blue-500"
                    style={{
                      width: `${Math.min(100, Math.max(0, score))}%`,
                    }}
                  />
                </div>
              )}
            </div>

            <div className="rounded-xl border border-zinc-800 bg-zinc-950/60 p-3">
              <p className="text-xs text-zinc-500">Classification</p>
              <p className="mt-2 text-base font-semibold capitalize text-zinc-100">
                {formatLabel(result.classification)}
              </p>
            </div>
          </div>

          {result.reasoning && (
            <div>
              <h4 className="text-xs font-semibold text-zinc-300">
                Analysis reasoning
              </h4>
              <p className="mt-1 text-xs leading-5 text-zinc-400">
                {result.reasoning}
              </p>
            </div>
          )}

          <div className="space-y-3">
            {sections.map((section) => (
              <div
                key={section.title}
                className="rounded-xl border border-zinc-800 bg-zinc-950/40 p-3"
              >
                <h4 className={`text-xs font-semibold ${section.color}`}>
                  {section.title} ({section.items.length})
                </h4>

                {section.items.length > 0 ? (
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-xs leading-5 text-zinc-400">
                    {section.items.map((item, index) => (
                      <li key={`${section.title}-${index}`}>{item}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-2 text-xs text-zinc-500">{section.empty}</p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default BehavioralConsistencyResult;
