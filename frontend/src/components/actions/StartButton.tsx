import { useState } from "react";

type Props = {
  onClick: () => void | Promise<void>;
  disabled?: boolean;
  loading?: boolean;
  loadingLabel?: string;
  className?: string;
};

export default function StartButton({
  onClick,
  disabled = false,
  loading = false,
  loadingLabel = "Starting...",
  className = "",
}: Props) {
  const [starting, setStarting] = useState(false);
  const isBusy = loading || starting;

  async function handleClick() {
    if (disabled || isBusy) return;
    setStarting(true);
    try {
      await onClick();
    } finally {
      setStarting(false);
    }
  }

  return (
    <button
      type="button"
      className={`primary-button start-button${className ? ` ${className}` : ""}`}
      disabled={disabled || isBusy}
      aria-busy={isBusy}
      onClick={() => void handleClick()}
    >
      {isBusy ? loadingLabel : "Start"}
    </button>
  );
}
