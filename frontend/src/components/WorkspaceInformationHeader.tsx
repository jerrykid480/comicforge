import { useId, useState, type ReactNode } from "react";
import { Info } from "lucide-react";

type Props = {
  title: string;
  titleId?: string;
  description: ReactNode;
  actions?: ReactNode;
};

export default function WorkspaceInformationHeader({ title, titleId, description, actions }: Props) {
  const descriptionId = useId();
  const [expanded, setExpanded] = useState(false);

  return (
    <section className="workspace-information-section" aria-label={title}>
      <div className="workspace-information-heading">
        <p className="eyebrow" id={titleId}>{title}</p>
        <div className="workspace-information-actions">
          {actions}
          <button
            type="button"
            className="icon-button workspace-information-toggle"
            aria-label={`${expanded ? "Hide" : "Show"} information about ${title.toLowerCase()}`}
            aria-expanded={expanded}
            aria-controls={descriptionId}
            onClick={() => setExpanded((current) => !current)}
          >
            <Info size={18} aria-hidden="true" />
          </button>
        </div>
      </div>
      {expanded && (
        <div className="workspace-information-text" id={descriptionId}>
          {description}
        </div>
      )}
    </section>
  );
}
