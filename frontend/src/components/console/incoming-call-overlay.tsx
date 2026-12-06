"use client";

import { useState } from "react";

import type {
  ConsoleIntent,
  IncomingCallPresentation,
} from "@/lib/presentation/console-state";

type IncomingCallOverlayProps = {
  call: IncomingCallPresentation;
  onIntent?: (intent: ConsoleIntent) => void;
};

export function IncomingCallOverlay({ call, onIntent }: IncomingCallOverlayProps) {
  const [localIntent, setLocalIntent] = useState<ConsoleIntent | null>(null);

  function handleDecline() {
    const intent = {
      type: "decline-call",
      payload: { affectedService: call.affectedService },
    } satisfies ConsoleIntent;

    setLocalIntent(intent);
    onIntent?.(intent);
  }

  const declineNotice =
    localIntent?.type === "decline-call"
      ? `Incoming call declined. ${call.declineExplanation}`
      : "";

  return (
    <section
      aria-describedby="incoming-call-guidance"
      aria-labelledby="incoming-call-title"
      aria-modal="true"
      className="incoming-call-overlay"
      data-intent-state={localIntent?.type ?? "none"}
      role="alertdialog"
    >
      <p aria-live="polite" className="sr-only" role="status">
        {declineNotice}
      </p>
      <div className="incoming-call-card">
        <span className="incoming-call-badge">
          <span aria-hidden="true" className="status-dot" />
          {call.badgeLabel}
        </span>

        <div aria-hidden="true" className="caller-avatar-wrap">
          <span className="caller-pulse caller-pulse--near" />
          <span className="caller-pulse caller-pulse--mid" />
          <span className="caller-pulse caller-pulse--far" />
          <span className="caller-avatar">{call.callerInitials}</span>
        </div>

        <h1 id="incoming-call-title">{call.headline}</h1>
        <p className="incoming-call-summary">
          <strong className="mono">{call.affectedService}</strong> {call.alertSummary}
        </p>
        <div className="incoming-call-details" aria-label="Alert details">
          <span className="status-chip"><span className="mono">{call.readinessLabel}</span></span>
          <span className="status-chip"><span className="mono">{call.restartLabel}</span></span>
          <span className="status-chip"><span className="mono">{call.lastChangeLabel}</span></span>
        </div>

        <div className="incoming-call-actions">
          <button
            aria-label={call.declineLabel}
            className="call-action call-action--decline"
            onClick={handleDecline}
            type="button"
          >
            <span aria-hidden="true" className="call-action__icon">×</span>
            <span>{call.declineLabel}</span>
          </button>
          <a aria-label={call.acceptLabel} className="call-action call-action--accept" href={call.acceptHref}>
            <span aria-hidden="true" className="call-action__icon">✆</span>
            <span>{call.acceptLabel}</span>
          </a>
        </div>

        <p className="incoming-call-guidance" id="incoming-call-guidance">
          {call.guidance}<br />
          {call.declineExplanation}
        </p>
      </div>
    </section>
  );
}
