import { useState } from "react";
import { createRoot } from "react-dom/client";
import { WorkspaceShell } from "../shell/WorkspaceShell";

function FirstPanel() {
  const [count, setCount] = useState(0);
  return (
    <>
      <button type="button" data-testid="increment" onClick={() => setCount((value) => value + 1)}>
        Increment {count}
      </button>
      <div data-testid="swipe-surface" style={{ minHeight: 48, padding: 12 }}>Swipe surface</div>
      <input data-testid="swipe-input" aria-label="Swipe test input" defaultValue="Editable value" />
      <div data-testid="nested-scroll" data-workspace-no-swipe style={{ height: 100, overflow: "auto" }}>
        <div style={{ width: 700, height: 180 }}>Nested scrollable content</div>
      </div>
      <div style={{ height: 1100, padding: 12 }}>Scrollable panel content</div>
    </>
  );
}

function SecondPanel() {
  return <div data-testid="second-panel-content">Second panel content</div>;
}

function Harness() {
  const singlePanel = new URLSearchParams(window.location.search).get("single") === "1";
  const panels = [
    { id: "first", label: "First Panel", content: <FirstPanel /> },
    { id: "second", label: "Second Panel", content: <SecondPanel /> },
  ];
  return (
    <WorkspaceShell
      workspaceId="workspace-shell-test"
      title="Workspace Shell Test"
      header={<header data-testid="workspace-header">Persistent workspace header</header>}
      panels={singlePanel ? panels.slice(0, 1) : panels}
      minWideWidth={760}
    />
  );
}

const root = document.getElementById("root");
if (!root) throw new Error("Workspace shell test root is missing.");
createRoot(root).render(<Harness />);
