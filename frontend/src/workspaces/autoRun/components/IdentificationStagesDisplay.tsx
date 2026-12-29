export type IdentificationStageStatus = "Done" | "In Progress" | "Pending";
export interface IdentificationStagesDisplayProps {
  readonly seriesStageStatus: IdentificationStageStatus;
  readonly issuesStageStatus: IdentificationStageStatus;
  readonly compareSaveStageStatus: IdentificationStageStatus;
}
function isStageStatus(value: unknown): value is IdentificationStageStatus {
  return value === "Done" || value === "In Progress" || value === "Pending";
}
export function isIdentificationStagesDisplayProps(value: unknown): value is IdentificationStagesDisplayProps {
  if (!value || typeof value !== "object") return false;
  const p = value as Record<string, unknown>;
  return isStageStatus(p.seriesStageStatus) && isStageStatus(p.issuesStageStatus) && isStageStatus(p.compareSaveStageStatus);
}
function stageDescription(stage: "series" | "issues" | "compare", status: IdentificationStageStatus): string {
  if (stage === "series") return status === "Done" ? "Series candidate confirmed" : status === "In Progress" ? "Searching and matching series candidates" : "Waiting for series identification";
  if (stage === "issues") return status === "Done" ? "Issue candidate identified" : status === "In Progress" ? "Comparing issue candidates and cover evidence" : "Waiting for series identification";
  return status === "Done" ? "Identification and metadata processing complete" : status === "In Progress" ? "Validating the match and saving metadata" : "Waiting for issue identification";
}
export default function IdentificationStagesDisplay({ seriesStageStatus, issuesStageStatus, compareSaveStageStatus }: IdentificationStagesDisplayProps) {
  const stages = [
    { id: "series", title: "Series identification", status: seriesStageStatus, number: "1" },
    { id: "issues", title: "Issue identification", status: issuesStageStatus, number: "2" },
    { id: "compare", title: "Compare & Save", status: compareSaveStageStatus, number: "3" },
  ] as const;
  return (
    <section className="auto-run-running-stages" aria-label="Identification stages">
      <h3>Identification Stages</h3>
      <div className="auto-run-running-stage-list">
        {stages.map((stage) => (
          <div className="auto-run-running-stage" data-stage-status={stage.status.toLowerCase().replace(" ", "-")} key={stage.id}>
            <span className="auto-run-stage-number" aria-hidden="true">{stage.status === "Done" ? "✓" : stage.number}</span>
            <div className="auto-run-stage-copy"><strong>{stage.title}</strong><small>{stageDescription(stage.id, stage.status)}</small></div>
            <span className="auto-run-stage-status">{stage.status}</span>
          </div>
        ))}
      </div>
    </section>
  );
}
