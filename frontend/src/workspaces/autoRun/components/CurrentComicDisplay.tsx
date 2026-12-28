export interface CurrentComicDisplayProps {
  readonly fileName: string;
  readonly seriesMatched: boolean;
  readonly currentStageLabel: string;
  readonly running: boolean;
  readonly isComplete: boolean;
}

export function isCurrentComicDisplayProps(value: unknown): value is CurrentComicDisplayProps {
  if (!value || typeof value !== "object") return false;
  const props = value as Record<string, unknown>;
  return typeof props.fileName === "string"
    && typeof props.seriesMatched === "boolean"
    && typeof props.currentStageLabel === "string"
    && typeof props.running === "boolean"
    && typeof props.isComplete === "boolean";
}

export default function CurrentComicDisplay({
  fileName,
  seriesMatched,
  currentStageLabel,
  running,
  isComplete,
}: CurrentComicDisplayProps) {
  return (
    <section aria-label="Current comic display">
      <div className="workspace-panel-heading auto-run-section-heading">
        <strong>Current Comic</strong>
        <span className="auto-run-running-state">{running ? "Running" : "Complete"}</span>
      </div>
      <section className="auto-run-current-comic" aria-label="Current comic">
        <p className="auto-run-running-eyebrow">CURRENT COMIC</p>
        <h3>{fileName || (isComplete ? "All comics processed" : "Preparing next comic")}</h3>
        <p className="auto-run-current-match">
          {isComplete ? "Batch complete" : seriesMatched ? "Series matched" : "Matching series"}
        </p>
        <strong className="auto-run-current-stage">{currentStageLabel}</strong>
      </section>
    </section>
  );
}
