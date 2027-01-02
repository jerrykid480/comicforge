import { useEffect, useState } from "react";
import "./comicvineUsage.css";

type ComicVineStatus = {
  configured: boolean;
  request_budget?: {
    hourly_limit?: number;
    by_resource?: Record<string, number>;
  };
  rate_limit_wait?: {
    wait_seconds: number;
  } | null;
};

function formatCountdown(seconds: number): string {
  const total = Math.max(0, Math.ceil(seconds));
  const minutes = Math.floor(total / 60);
  const remaining = total % 60;
  return `${String(minutes).padStart(2, "0")}:${String(remaining).padStart(2, "0")}`;
}

function UsageBar({ label, used, limit }: { label: string; used: number; limit: number }) {
  const percentage = limit > 0 ? Math.min(100, (used / limit) * 100) : 0;
  return (
    <div className="comicvine-usage-row">
      <div className="comicvine-usage-meta">
        <span>{label}</span>
        <strong>{used}/{limit}</strong>
      </div>
      <div
        className="comicvine-usage-track"
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={limit}
        aria-valuenow={Math.min(used, limit)}
      >
        <span style={{ width: percentage + "%" }} />
      </div>
    </div>
  );
}

export default function ComicVineUsage({ open, redesigned }: { open: boolean; redesigned: boolean }) {
  const [status, setStatus] = useState<ComicVineStatus | null>(null);
  const [secondsRemaining, setSecondsRemaining] = useState(0);

  useEffect(() => {
    if (!open || !redesigned) return;
    let mounted = true;

    const refresh = async () => {
      try {
        const response = await fetch("/api/providers/comicvine/status");
        if (!response.ok) return;
        const next = await response.json() as ComicVineStatus;
        if (!mounted) return;
        setStatus(next);
        setSecondsRemaining(next.rate_limit_wait ? Math.ceil(next.rate_limit_wait.wait_seconds) : 0);
      } catch {
        // Usage is supplementary and must not interfere with Activity Center.
      }
    };

    void refresh();
    const interval = window.setInterval(() => { void refresh(); }, 5000);
    return () => {
      mounted = false;
      window.clearInterval(interval);
    };
  }, [open, redesigned]);

  const paused = Boolean(status?.rate_limit_wait);
  useEffect(() => {
    if (!open || !redesigned || !paused) return;
    const interval = window.setInterval(() => {
      setSecondsRemaining(value => Math.max(0, value - 1));
    }, 1000);
    return () => window.clearInterval(interval);
  }, [open, redesigned, paused]);

  if (!open || !redesigned || !status?.configured) return null;

  if (paused) {
    return (
      <div className="comicvine-usage comicvine-usage-paused">
        <strong role="timer" aria-label="ComicVine pause countdown" aria-live="off">
          {formatCountdown(secondsRemaining)}
        </strong>
      </div>
    );
  }

  const resources = status.request_budget?.by_resource ?? {};
  const limit = status.request_budget?.hourly_limit ?? 200;
  // Search and detail endpoints have independent limiter buckets. Each display
  // shows the most-used bucket in its resource family rather than summing
  // independent quotas into a misleading combined percentage.
  const volumeUsed = Math.max(0, Number(resources.search ?? 0), Number(resources.volume ?? 0));
  const issueUsed = Math.max(0, Number(resources.issues ?? 0), Number(resources.issue ?? 0));

  return (
    <section className="comicvine-usage" aria-label="ComicVine API usage">
      <div className="comicvine-usage-heading">ComicVine API usage</div>
      <div className="comicvine-usage-bars">
        <UsageBar label="Volume requests" used={volumeUsed} limit={limit} />
        <UsageBar label="Issue requests" used={issueUsed} limit={limit} />
      </div>
    </section>
  );
}
