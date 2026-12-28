import type { ReactNode } from "react";
import { WorkspaceShell, type WorkspaceShellProps } from "./WorkspaceShell";
import {
  getMissingWorkspaceComponents,
  renderWorkspaceComponent,
  type WorkspaceComponentRegistry,
} from "../workspaceComponentRegistry";
import type { WorkspaceDefinition } from "../workspaceTypes";

export interface WorkspaceRendererProps {
  readonly definition: WorkspaceDefinition;
  readonly registry: WorkspaceComponentRegistry;
  readonly componentContext: unknown;
  readonly header?: ReactNode;
  readonly minWideWidth?: number;
  readonly initialActivePanelId?: string;
  readonly onActivePanelChange?: WorkspaceShellProps["onActivePanelChange"];
  readonly showPanelHeadings?: boolean;
}

export function WorkspaceRenderer({
  definition,
  registry,
  componentContext,
  header,
  minWideWidth,
  initialActivePanelId,
  onActivePanelChange,
  showPanelHeadings,
}: WorkspaceRendererProps) {
  const missing = getMissingWorkspaceComponents(definition, registry);
  if (missing.length > 0) {
    throw new Error(
      `Workspace "${definition.id}" is missing component registrations: ${missing.join(", ")}`,
    );
  }

  const panels = definition.panels.map((panel) => ({
    id: panel.id,
    label: panel.label,
    content: (
      <div className="workspace-shell__component-list">
        {panel.componentIds.map((componentId) => (
          <div className="workspace-shell__component-slot" key={componentId} data-workspace-component-id={componentId}>
            {renderWorkspaceComponent(registry, componentId, componentContext)}
          </div>
        ))}
      </div>
    ),
  }));

  return (
    <WorkspaceShell
      workspaceId={definition.id}
      title={definition.label}
      header={header}
      panels={panels}
      minWideWidth={minWideWidth}
      initialActivePanelId={initialActivePanelId}
      onActivePanelChange={onActivePanelChange}
      showPanelHeadings={showPanelHeadings}
    />
  );
}
