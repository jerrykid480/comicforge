import { useEffect, useRef, useState } from "react";

export type ConfirmDialogAction = {
  label: string;
  variant?: "primary" | "secondary" | "danger";
  disabled?: boolean;
  onClick: () => void | Promise<void>;
};

type ConfirmDialogProps = {
  title: string;
  description: string;
  actions: ConfirmDialogAction[];
  onClose: () => void;
};

export default function ConfirmDialog({ title, description, actions, onClose }: ConfirmDialogProps) {
  const [busy, setBusy] = useState(false);
  const dialogRef = useRef<HTMLElement>(null);

  useEffect(() => {
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialogRef.current?.focus();
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !busy) onClose();
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      previousFocus?.focus();
    };
  }, [busy, onClose]);

  async function runAction(action: ConfirmDialogAction) {
    if (busy || action.disabled) return;
    setBusy(true);
    try {
      await action.onClick();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="confirm-dialog-backdrop" role="presentation" onMouseDown={(event) => {
      if (event.target === event.currentTarget && !busy) onClose();
    }}>
      <section ref={dialogRef} className="confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="confirm-dialog-title" aria-describedby="confirm-dialog-description" tabIndex={-1}>
        <h2 id="confirm-dialog-title">{title}</h2>
        <p id="confirm-dialog-description">{description}</p>
        <div className="confirm-dialog-actions">
          {actions.map((action) => (
            <button
              key={action.label}
              type="button"
              className={action.variant === "primary" ? "primary-button" : action.variant === "danger" ? "secondary-button danger-button" : "secondary-button"}
              disabled={busy || action.disabled}
              onClick={() => void runAction(action)}
            >
              {busy ? "Please wait..." : action.label}
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
