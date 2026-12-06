import type { IncomingCallPresentation } from "@/lib/presentation/console-state";

type IncomingCallOverlayProps = {
  call: IncomingCallPresentation;
};

export function IncomingCallOverlay({ call }: IncomingCallOverlayProps) {
  return (
    <section
      aria-describedby="incoming-call-guidance"
      aria-labelledby="incoming-call-title"
      aria-modal="true"
      className="incoming-call-overlay"
      role="alertdialog"
    >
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
          <button aria-label={call.declineLabel} className="call-action call-action--decline" type="button">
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
