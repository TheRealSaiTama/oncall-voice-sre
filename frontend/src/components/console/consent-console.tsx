"use client";

import type {
  ConsentConsoleIntent,
  ConsentConsolePresentationState,
} from "@/lib/presentation/console-state";

import { Button, ConsoleShell, Panel, StatusChip } from "./console-primitives";

type ConsentConsoleProps = {
  state: ConsentConsolePresentationState;
  onIntent?: (intent: ConsentConsoleIntent) => void;
};

export function ConsentConsole({ state, onIntent }: ConsentConsoleProps) {
  const { incident } = state;
  const { investigation, voiceCall } = incident;

  function handleNavigation(href: string) {
    onIntent?.({ type: "navigate", payload: { href } });
  }

  function handleMute() {
    onIntent?.({ type: "toggle-mute", payload: { incidentId: incident.id } });
  }

  function handleEndCall() {
    onIntent?.({ type: "end-call", payload: { incidentId: incident.id } });
  }

  return (
    <ConsoleShell>
      <header className="topbar">
        <a
          aria-label={`${state.brandName} console home`}
          className="brand"
          href="#incident-console"
        >
          <span aria-hidden="true" className="brand__mark">OC</span>
          <span>{state.brandName}</span>
        </a>
        <nav aria-label="Primary navigation" className="topnav">
          {state.navigation.map((item) => (
            <a
              aria-current={item.isActive ? "page" : undefined}
              className={`topnav__item${item.isActive ? " topnav__item--active" : ""}`}
              href={item.href}
              key={item.label}
              onClick={() => handleNavigation(item.href)}
            >
              {item.label}
            </a>
          ))}
        </nav>
        <div aria-label="Live incident status" className="topbar__status">
          <StatusChip><span className="mono">{state.environment}</span></StatusChip>
          {state.consoleStatuses.map((status) => (
            <StatusChip key={status.label} tone={status.tone}>{status.label}</StatusChip>
          ))}
          <StatusChip tone="red"><span className="mono">{incident.id}</span></StatusChip>
          <span className="incident-clock investigating-clock">{incident.elapsedTime}</span>
          <span aria-label={state.avatarLabel} className="avatar">{state.avatarInitials}</span>
        </div>
      </header>

      <div className="investigating-grid consent-grid" id="incident-console">
        <aside aria-label="Incident status" className="investigating-left-column">
          <Panel aria-labelledby="service-map-title" className="investigating-service-map">
            <header className="panel__header">
              <h2 id="service-map-title">Service map</h2>
              <span className="investigating-poll-label mono">{incident.pollLabel}</span>
            </header>
            <div className="investigating-service-flow">
              {state.services.map((service, index) => (
                <div key={service.id}>
                  {index > 0 && (
                    <span
                      aria-hidden="true"
                      className={`investigating-service-link${service.name === "redis" ? " investigating-service-link--failure" : ""}`}
                    />
                  )}
                  <article className={`investigating-service-card investigating-service-card--${service.status.tone}`}>
                    <div className="investigating-service-heading">
                      <div>
                        <h3>{service.name}</h3>
                        <p className="mono">{service.image}</p>
                      </div>
                      <StatusChip tone={service.status.tone}>{service.status.label}</StatusChip>
                    </div>
                    <div aria-label={`${service.name} pod status`} className="pods">
                      {service.pods.map((pod, podIndex) => (
                        <span
                          aria-hidden="true"
                          className={`pod pod--${pod}`}
                          key={`${service.id}-${podIndex}`}
                        />
                      ))}
                    </div>
                    <p className={`investigating-service-detail investigating-service-detail--${service.detailTone}`}>
                      {service.detail}
                    </p>
                  </article>
                </div>
              ))}
            </div>
          </Panel>

          <Panel aria-labelledby="firing-alert-title" className="firing-alert">
            <header className="panel__header">
              <h2 id="firing-alert-title">Firing alert</h2>
              <StatusChip tone="red"><span className="mono">{incident.firingAlert.severity}</span></StatusChip>
            </header>
            <div className="firing-alert__body">
              <p>{incident.firingAlert.summary}</p>
              <span className="mono">{incident.firingAlert.timing}</span>
            </div>
          </Panel>
        </aside>

        <Panel as="section" aria-labelledby="voice-call-title" className="voice-call-panel consent-voice-call-panel">
          <header className="panel__header">
            <h2 id="voice-call-title">Voice call</h2>
            <div className="voice-call-header-status">
              <StatusChip><span className="mono">{voiceCall.transportLabel}</span></StatusChip>
              <StatusChip><span className="mono">{voiceCall.latencyLabel}</span></StatusChip>
            </div>
          </header>
          <div className="voice-orb-section">
            <div aria-hidden="true" className="voice-orb-wrap consent-voice-orb-wrap">
              <span className="voice-orb-ring voice-orb-ring--near" />
              <span className="voice-orb-ring voice-orb-ring--mid" />
              <span className="voice-orb-ring voice-orb-ring--far" />
              <span className="voice-orb" />
            </div>
            <p className="voice-orb-state">{voiceCall.activityLabel}</p>
            <p className="voice-orb-summary">{voiceCall.activitySummary}</p>
          </div>
          <div aria-label="Voice call controls" className="voice-call-controls">
            <Button aria-label="Mute microphone" onClick={handleMute} size="small">{voiceCall.muteLabel}</Button>
            <Button size="small">{voiceCall.subtitlesLabel}</Button>
            <Button aria-label="Hang up call" onClick={handleEndCall} size="small" variant="danger">{voiceCall.hangUpLabel}</Button>
          </div>
          <section aria-labelledby="transcript-title" className="transcript consent-transcript">
            <header className="transcript__header">
              <h2 id="transcript-title">{voiceCall.transcriptLabel}</h2>
              <span>{voiceCall.transcriptContext}</span>
            </header>
            {incident.transcript.map((turn, index) => (
              <div key={turn.id}>
                <div className="transcript-message">
                  <span aria-label={turn.speakerLabel} className={`transcript-speaker transcript-speaker--${turn.speaker}`}>
                    {turn.speakerInitials}
                  </span>
                  <div>
                    <p className="transcript-meta">{turn.speakerLabel} · {turn.timestamp}</p>
                    <p className="transcript-bubble">{turn.text}{turn.translation && <span>{turn.translation}</span>}</p>
                  </div>
                </div>
                {index === 1 && (
                  <p className="blocked-request" role="alert">
                    <span aria-hidden="true">⛔</span> engineer_request · refused: destructive mass action
                  </p>
                )}
              </div>
            ))}
          </section>
        </Panel>

        <Panel as="aside" aria-labelledby="investigation-title" className="investigation-panel consent-investigation-panel">
          <header className="panel__header">
            <h2 id="investigation-title">{investigation.title}</h2>
            <StatusChip tone={investigation.collectionStatus.tone}><span className="mono">{investigation.collectionStatus.label}</span></StatusChip>
          </header>
          <div className="investigation-panel__body consent-investigation-panel__body">
            <article className="investigation-card consent-card consent-card--classification">
              <div className="investigation-card__heading">
                <h3>{investigation.classification.label}</h3>
                <StatusChip tone={investigation.classification.agreement.tone}>{investigation.classification.agreement.label}</StatusChip>
              </div>
              <div className="consent-card__value-row">
                <strong className="mono">{investigation.classification.value}</strong>
                <strong className="mono">{investigation.classification.confidence}</strong>
              </div>
              <div aria-label={`${investigation.classification.confidence} confidence`} className="confidence-bar"><span /></div>
              <div className="consent-card__alternatives mono">
                {investigation.classification.alternatives.map((alternative) => <span key={alternative}>{alternative}</span>)}
              </div>
            </article>

            <article className="investigation-card consent-card consent-card--root-error">
              <h3>{investigation.rootError.label}</h3>
              <p className="investigation-code mono">{investigation.rootError.code}</p>
              <p className="consent-card__facts mono">{investigation.rootError.facts}</p>
            </article>

            <article className="investigation-card consent-card consent-card--last-change">
              <h3>{investigation.lastChange.label}</h3>
              <p className="investigation-code mono">
                <span className="diff-remove">{investigation.lastChange.removedValue}</span>{"  "}
                <span className="diff-add">{investigation.lastChange.addedValue}</span>{"  "}
                <span className="diff-limit">{investigation.lastChange.limit}</span>
              </p>
            </article>

            <article className="investigation-card consent-card consent-card--knowledge">
              <h3>Cited knowledge · bge-m3 + rerank</h3>
              {investigation.citedKnowledge.map((entry) => (
                <div className="consent-knowledge-row" key={entry.source}>
                  <span><strong className="mono">{entry.source}</strong> {entry.description}</span>
                  <span className="mono">{entry.confidence}</span>
                </div>
              ))}
            </article>

            <article className="investigation-card consent-card consent-card--proposal">
              <div className="investigation-card__heading">
                <h3>Proposed fix · {investigation.proposedFix.id}</h3>
                <span
                  aria-label={`Consent status: ${investigation.proposedFix.consent.status.label}`}
                  role="status"
                >
                  <StatusChip tone={investigation.proposedFix.consent.status.tone}>
                    {investigation.proposedFix.consent.status.label}
                  </StatusChip>
                </span>
              </div>
              <strong className="consent-proposal__command mono">{investigation.proposedFix.command}</strong>
              <p className="consent-proposal__rationale">{investigation.proposedFix.rationale}</p>
              <div className="investigation-evidence-tags">
                <StatusChip><span className="mono">{investigation.proposedFix.kind}</span></StatusChip>
                <StatusChip><span className="mono">{investigation.proposedFix.patchHash}</span></StatusChip>
                <StatusChip tone="green">{investigation.proposedFix.validation}</StatusChip>
                <StatusChip><span className="mono">{investigation.proposedFix.expiry}</span></StatusChip>
              </div>
            </article>

            <article
              aria-label={`Blocked request: ${investigation.blockedRequest.request} ${investigation.blockedRequest.decision} ${investigation.blockedRequest.reason}`}
              className="blocked-request-card"
              role="status"
            >
              <span><span aria-hidden="true">⛔</span> {investigation.blockedRequest.request} → <strong>{investigation.blockedRequest.decision}</strong> · {investigation.blockedRequest.reason}</span>
              <span className="mono">{investigation.blockedRequest.timestamp}</span>
            </article>
          </div>
        </Panel>

        <Panel as="section" aria-labelledby="workflow-title" className="workflow-rail">
          <header className="workflow-rail__header">
            <h2 id="workflow-title">{incident.progressTitle}</h2>
            <p>{incident.progressNotice}</p>
          </header>
          <ol className="workflow-steps">
            {incident.workflowSteps.map((step, index) => (
              <li className={`workflow-step workflow-step--${step.state}`} key={step.label}>
                <span className="workflow-step__number">{step.value}</span>
                <span>{step.label}</span>
                {index < incident.workflowSteps.length - 1 && (
                  <span aria-hidden="true" className={`workflow-step__line${step.state === "complete" ? " workflow-step__line--complete" : ""}`} />
                )}
              </li>
            ))}
          </ol>
          <dl className="workflow-metrics">
            {incident.workflowMetrics.map((metric) => (
              <div key={metric.label}><dt>{metric.label}</dt><dd className="mono">{metric.value}</dd></div>
            ))}
          </dl>
        </Panel>
      </div>
    </ConsoleShell>
  );
}
