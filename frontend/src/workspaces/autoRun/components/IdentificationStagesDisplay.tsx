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
  const props = value as Record<string, unknown>;
  return isStageStatus(props.seriesStageStatus)
    && isStageStatus(props.issuesStageStatus)
    && isStageStatus(props.compareSaveStageStatus);
}

export default function IdentificationStagesDisplay({
  seriesStageStatus,
  issuesStageStatus,
  compareSaveStageStatus,
}: IdentificationStagesDisplayProps) {
  return (
    <section className="auto-run-running-stages" aria-label="Identification stages">
      <h3>Identification Stages</h3>
      <div className="auto-run-running-stage" data-stage-status={seriesStageStatus.toLowerCase().replace(" ", "-")}>
        <strong>Series</strong><span>{seriesStageStatus}</span>
      </div>
      <div className="auto-run-running-stage" data-stage-status={issuesStageStatus.toLowerCase().replace(" ", "-")}>
        <strong>Issues</strong><span>{issuesStageStatus}</span>
      </div>
      <div className="auto-run-running-stage" data-stage-status={compareSaveStageStatus.toLowerCase().replace(" ", "-")}>
        <strong>Compare &amp; Save</strong><span>{compareSaveStageStatus}</span>
      </div>
    </section>
  );
}
