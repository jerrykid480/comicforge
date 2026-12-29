import {
  useEffect,
  useId,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from "react";
import "./workspaceShell.css";

export const DEFAULT_WORKSPACE_WIDE_WIDTH = 760;
const SWIPE_DISTANCE = 60;
const SWIPE_DIRECTION_RATIO = 1.25;
const SWIPE_EXCLUDED_SELECTOR = "button, input, textarea, select, a, [contenteditable='true'], [data-workspace-no-swipe]";

export interface WorkspaceShellPanel {
  readonly id: string;
  readonly label: string;
  readonly content: ReactNode;
}

export interface WorkspaceShellProps {
  readonly workspaceId: string;
  readonly title: string;
  readonly header?: ReactNode;
  readonly panels: readonly WorkspaceShellPanel[];
  readonly initialActivePanelId?: string;
  readonly minWideWidth?: number;
  readonly showPanelHeadings?: boolean;
  readonly onActivePanelChange?: (panelId: string) => void;
}

interface SwipeStart {
  readonly pointerId: number;
  readonly x: number;
  readonly y: number;
}

export function WorkspaceShell({
  workspaceId,
  title,
  header,
  panels,
  initialActivePanelId,
  minWideWidth = DEFAULT_WORKSPACE_WIDE_WIDTH,
  showPanelHeadings = true,
  onActivePanelChange,
}: WorkspaceShellProps) {
  if (panels.length < 1 || panels.length > 2) {
    throw new Error("A workspace shell must receive one or two panels.");
  }
  if (new Set(panels.map((panel) => panel.id)).size !== panels.length) {
    throw new Error("Workspace panel IDs must be unique.");
  }

  const rootRef = useRef<HTMLDivElement | null>(null);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const swipeStartRef = useRef<SwipeStart | null>(null);
  const generatedId = useId().replace(/:/g, "");
  const [containerWidth, setContainerWidth] = useState(0);
  const [activePanelId, setActivePanelId] = useState(
    initialActivePanelId && panels.some((panel) => panel.id === initialActivePanelId)
      ? initialActivePanelId
      : panels[0].id,
  );

  useEffect(() => {
    const element = rootRef.current;
    if (!element) return;

    const updateWidth = () => setContainerWidth(element.getBoundingClientRect().width);
    updateWidth();

    if (typeof ResizeObserver !== "undefined") {
      const observer = new ResizeObserver((entries) => {
        const entry = entries[0];
        if (entry) setContainerWidth(entry.contentRect.width);
      });
      observer.observe(element);
      return () => observer.disconnect();
    }

    window.addEventListener("resize", updateWidth);
    return () => window.removeEventListener("resize", updateWidth);
  }, []);

  useEffect(() => {
    if (!panels.some((panel) => panel.id === activePanelId)) {
      const fallbackPanelId = panels[0].id;
      setActivePanelId(fallbackPanelId);
      onActivePanelChange?.(fallbackPanelId);
    }
  }, [activePanelId, onActivePanelChange, panels]);

  const isWide = panels.length === 1 || containerWidth >= minWideWidth;
  const activePanelIndex = Math.max(0, panels.findIndex((panel) => panel.id === activePanelId));
  const changeActivePanel = (index: number) => {
    const panel = panels[index];
    if (!panel) return;
    setActivePanelId(panel.id);
    onActivePanelChange?.(panel.id);
  };

  const handleTabKeyDown = (event: ReactKeyboardEvent<HTMLButtonElement>, index: number) => {
    let nextIndex: number | null = null;
    if (event.key === "ArrowRight") nextIndex = (index + 1) % panels.length;
    else if (event.key === "ArrowLeft") nextIndex = (index - 1 + panels.length) % panels.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = panels.length - 1;
    if (nextIndex === null) return;
    event.preventDefault();
    changeActivePanel(nextIndex);
    tabRefs.current[nextIndex]?.focus();
  };

  const handlePointerDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (isWide || panels.length < 2 || event.pointerType !== "touch" || !event.isPrimary) return;
    const target = event.target;
    if (target instanceof Element && target.closest(SWIPE_EXCLUDED_SELECTOR)) return;
    swipeStartRef.current = {
      pointerId: event.pointerId,
      x: event.clientX,
      y: event.clientY,
    };
  };

  const handlePointerUp = (event: ReactPointerEvent<HTMLDivElement>) => {
    const start = swipeStartRef.current;
    swipeStartRef.current = null;
    if (!start || start.pointerId !== event.pointerId || isWide || panels.length < 2) return;
    if (event.target instanceof Element && event.target.closest(SWIPE_EXCLUDED_SELECTOR)) return;

    const deltaX = event.clientX - start.x;
    const deltaY = event.clientY - start.y;
    if (Math.abs(deltaX) < SWIPE_DISTANCE || Math.abs(deltaX) < Math.abs(deltaY) * SWIPE_DIRECTION_RATIO) return;

    const nextIndex = deltaX < 0
      ? Math.min(panels.length - 1, activePanelIndex + 1)
      : Math.max(0, activePanelIndex - 1);
    if (nextIndex !== activePanelIndex) changeActivePanel(nextIndex);
  };

  const clearPointer = () => {
    swipeStartRef.current = null;
  };

  return (
    <div
      ref={rootRef}
      className="workspace-shell"
      data-workspace-id={workspaceId}
      data-panel-count={panels.length}
      data-layout={isWide ? "wide" : "narrow"}
      data-container-width={Math.round(containerWidth)}
    >
      {header && <div className="workspace-shell__header">{header}</div>}

      {panels.length === 2 && !isWide && (
        <div className="workspace-shell__navigation" role="tablist" aria-label={`${title} panels`}>
          {panels.map((panel, index) => {
            const selected = panel.id === activePanelId;
            const tabId = `${generatedId}-tab-${panel.id}`;
            const panelId = `${generatedId}-panel-${panel.id}`;
            return (
              <button
                key={panel.id}
                ref={(element) => { tabRefs.current[index] = element; }}
                id={tabId}
                type="button"
                role="tab"
                aria-selected={selected}
                aria-controls={panelId}
                tabIndex={selected ? 0 : -1}
                className={selected ? "workspace-shell__tab is-active" : "workspace-shell__tab"}
                onClick={() => changeActivePanel(index)}
                onKeyDown={(event) => handleTabKeyDown(event, index)}
              >
                <span className="workspace-shell__tab-number">{index + 1}</span>
                <span>{panel.label}</span>
              </button>
            );
          })}
        </div>
      )}

      <div
        className="workspace-shell__panel-viewport"
        onPointerDown={handlePointerDown}
        onPointerUp={handlePointerUp}
        onPointerCancel={clearPointer}
      >
        {panels.map((panel) => {
          const selected = panel.id === activePanelId;
          const hidden = !isWide && !selected;
          const tabId = `${generatedId}-tab-${panel.id}`;
          const panelId = `${generatedId}-panel-${panel.id}`;
          return (
            <section
              key={panel.id}
              id={panelId}
              role="tabpanel"
              aria-labelledby={!isWide && panels.length === 2 ? tabId : undefined}
              aria-label={panel.label}
              aria-hidden={hidden}
              hidden={hidden}
              inert={hidden}
              className="workspace-panel workspace-shell__panel"
              data-workspace-panel-id={panel.id}
            >
              {showPanelHeadings && (
                <div className="workspace-shell__panel-heading workspace-panel-heading">
                  <h2>{panel.label}</h2>
                </div>
              )}
              <div className="workspace-shell__panel-content workspace-panel-content">{panel.content}</div>
            </section>
          );
        })}
      </div>
    </div>
  );
}
