import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

export type ConfirmDialogAction = {
  label: string;
  variant?: "primary" | "secondary" | "danger";
  disabled?: boolean;
  onClick: () => void | Promise<void>;
  icon?: LucideIcon;
};

type ConfirmDialogProps = {
  title: string;
  description?: string;
  children?: ReactNode;
  actions?: ConfirmDialogAction[];
  actionLayout?: "default" | "icon";
  onClose: () => void;
  role?: "dialog" | "alertdialog";
  closeOnEscape?: boolean;
  closeOnBackdrop?: boolean;
  onActionError?: (error: unknown) => void;
};

export default function ConfirmDialog({
  title,
  description,
  children,
  actions = [],
  actionLayout = "default",
  onClose,
  role = "dialog",
  closeOnEscape = true,
  closeOnBackdrop = true,
  onActionError,
}: ConfirmDialogProps) {
  const [busy, setBusy] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const dialogRef = useRef<HTMLElement>(null);
  const onCloseRef = useRef(onClose);
  const onActionErrorRef = useRef(onActionError);
  const busyRef = useRef(false);
  const titleId = useId();
  const descriptionId = useId();

  onCloseRef.current = onClose;
  onActionErrorRef.current = onActionError;

  useEffect(() => {
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const dialog = dialogRef.current;
    const focusableSelector = [
      "a[href]",
      "area[href]",
      "button:not([disabled])",
      "input:not([disabled]):not([type='hidden'])",
      "select:not([disabled])",
      "textarea:not([disabled])",
      "[tabindex]:not([tabindex='-1'])",
    ].join(",");

    const focusInitialElement = () => {
      const first = dialog?.querySelector<HTMLElement>(focusableSelector);
      (first ?? dialog)?.focus();
    };

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        if (closeOnEscape && !busyRef.current) {
          event.preventDefault();
          onCloseRef.current();
        }
        return;
      }

      if (event.key !== "Tab" || !dialog) return;
      const focusable = Array.from(dialog.querySelectorAll<HTMLElement>(focusableSelector))
        .filter((element) => element.getAttribute("aria-hidden") !== "true");
      if (focusable.length === 0) {
        event.preventDefault();
        dialog.focus();
        return;
      }

      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && (document.activeElement === first || !dialog.contains(document.activeElement))) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (document.activeElement === last || !dialog.contains(document.activeElement))) {
        event.preventDefault();
        first.focus();
      }
    }

    focusInitialElement();
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      previousFocus?.focus();
    };
  }, [closeOnEscape]);

  async function runAction(action: ConfirmDialogAction) {
    if (busyRef.current || action.disabled) return;
    busyRef.current = true;
    setBusy(true);
    setBusyAction(action.label);
    try {
      await action.onClick();
    } catch (error) {
      onActionErrorRef.current?.(error);
    } finally {
      busyRef.current = false;
      setBusy(false);
      setBusyAction(null);
    }
  }

  return (
    <div
      className="confirm-dialog-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (closeOnBackdrop && event.target === event.currentTarget && !busyRef.current) {
          onCloseRef.current();
        }
      }}
    >
      <section
        ref={dialogRef}
        className="confirm-dialog"
        role={role}
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descriptionId : undefined}
        tabIndex={-1}
      >
        <h2 id={titleId}>{title}</h2>
        {description && <p id={descriptionId}>{description}</p>}
        {children && <div className="confirm-dialog-content">{children}</div>}
        {actions.length > 0 && (
          <div className={`confirm-dialog-actions${actionLayout === "icon" ? " icon-actions" : ""}`}>
            {actions.map((action) => (
              <button
                key={action.label}
                type="button"
                className={(action.variant === "primary" ? "primary-button" : action.variant === "danger" ? "secondary-button danger-button" : "secondary-button") + (actionLayout === "icon" ? " confirm-dialog-icon-action" : "")}
                disabled={busy || action.disabled}
                onClick={() => void runAction(action)}
              >
                {action.icon && <action.icon size={21} aria-hidden="true" />}
                {action.icon ? <span>{busyAction === action.label ? "Please wait..." : action.label}</span> : busyAction === action.label ? "Please wait..." : action.label}
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
