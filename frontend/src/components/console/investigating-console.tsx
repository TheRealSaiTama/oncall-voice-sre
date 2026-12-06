"use client";

import type {
  InvestigationConsoleIntent,
  InvestigationConsolePresentationState,
} from "@/lib/presentation/console-state";

import { Button, ConsoleShell, Panel, StatusChip } from "./console-primitives";
import { EvidenceDrawer } from "./evidence-drawer";

type InvestigatingConsoleProps = {
  state: InvestigationConsolePresentationState;
  onIntent?: (intent: InvestigationConsoleIntent) => void;
};

export function InvestigatingConsole({ state, onIntent }: InvestigatingConsoleProps) {
  const { incident } = state;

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
        <a className="brand" href="#incident-console" aria-label={`${state.brandName} console home`}>
          <span className="brand__mark" aria-hidden="true">OC</span>
          <span>{state.brandName}</span>
        </a>
        <nav className="topnav" aria-label="Primary navigation">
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
        <div className="topbar__status" aria-label="Live incident status">
          <StatusChip><span className="mono">{state.environment}</span></StatusChip>
          {state.consoleStatuses.map((status) => (
            <StatusChip key={status.label} tone={status.tone}>{status.label}</StatusChip>
          ))}
          <StatusChip tone="red"><span className="mono">{incident.id}</span></StatusChip>
          <span className="incident-clock investigating-clock">{incident.elapsedTime}</span>
          <span className="avatar" aria-label={state.avatarLabel}>{state.avatarInitials}</span>
        </div>
      </header>

      <div className="investigating-grid" id="incident-console">
        <aside className="investigating-left-column" aria-label="Incident status">
          <Panel className="investigating-service-map" aria-labelledby="service-map-title">
            <header className="panel__header">
              <h2 id="service-map-title">Service map</h2>
              <span className="investigating-poll-label mono">{incident.pollLabel}</span>
            </header>
            <div className="investigating-service-flow">
              {state.services.map((service, index) => (
                <div key={service.id}>
                  {index > 0 && <span aria-hidden="true" className={`investigating-service-link${service.name === "redis" ? " investigating-service-link--failure" : ""}`} />}
                  <article className={`investigating-service-card investigating-service-card--${service.status.tone}`}>
                    <div className="investigating-service-heading">
                      <div>
                        <h3>{service.name}</h3>
                        <p className="mono">{service.image}</p>
                      </div>
                      <StatusChip tone={service.status.tone}>{service.status.label}</StatusChip>
                    </div>
                    <div className="pods" aria-label={`${service.name} pod status`}>
                      {service.pods.map((pod, podIndex) => (
                        <span className={`pod pod--${pod}`} key={`${service.id}-${podIndex}`} aria-hidden="true" />
                      ))}
                    </div>
                    <p className={`investigating-service-detail investigating-service-detail--${service.detailTone}`}>{service.detail}</p>
                  </article>
                </div>
              ))}
            </div>
          </Panel>

          <Panel className="firing-alert" aria-labelledby="firing-alert-title">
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

        <Panel as="section" className="voice-call-panel" aria-labelledby="voice-call-title">
          <header className="panel__header">
            <h2 id="voice-call-title">Voice call</h2>
            <div className="voice-call-header-status">
              <StatusChip><span className="mono">{incident.voiceCall.transportLabel}</span></StatusChip>
              <StatusChip><span className="mono">{incident.voiceCall.latencyLabel}</span></StatusChip>
            </div>
          </header>
          <div className="voice-orb-section">
            <div className="voice-orb-wrap" aria-hidden="true">
              <span className="voice-orb-ring voice-orb-ring--near" />
              <span className="voice-orb-ring voice-orb-ring--mid" />
              <span className="voice-orb-ring voice-orb-ring--far" />
              <span className="voice-orb" />
            </div>
            <p className="voice-orb-state">{incident.voiceCall.activityLabel}</p>
            <p className="voice-orb-summary">{incident.voiceCall.activitySummary}</p>
          </div>
          <div className="voice-call-controls" aria-label="Voice call controls">
            <Button size="small" aria-label="Mute microphone" onClick={handleMute}>{incident.voiceCall.muteLabel}</Button>
            <Button size="small">{incident.voiceCall.subtitlesLabel}</Button>
            <Button size="small" variant="danger" aria-label="Hang up call" onClick={handleEndCall}>{incident.voiceCall.hangUpLabel}</Button>
          </div>
          <section className="transcript" aria-labelledby="transcript-title">
            <header className="transcript__header">
              <h2 id="transcript-title">{incident.voiceCall.transcriptLabel}</h2>
              <span>{incident.voiceCall.transcriptContext}</span>
            </header>
            {incident.transcript.map((turn) => (
              <div className="transcript-message" key={turn.id}>
                <span className={`transcript-speaker transcript-speaker--${turn.speaker}`} aria-label={turn.speakerLabel}>{turn.speakerInitials}</span>
                <div>
                  <p className="transcript-meta">{turn.speakerLabel} · {turn.timestamp}</p>
                  <p className="transcript-bubble">{turn.text}{turn.translation && <span>{turn.translation}</span>}</p>
                </div>
              </div>
            ))}
            <p className="investigating-tool mono">{incident.voiceCall.toolActivity}</p>
          </section>
        </Panel>

        <Panel as="aside" className="investigation-panel" aria-labelledby="investigation-title">
          <header className="panel__header">
            <h2 id="investigation-title">{incident.investigation.title}</h2>
            <StatusChip tone={incident.investigation.collectionStatus.tone}><span className="mono">{incident.investigation.collectionStatus.label}</span></StatusChip>
          </header>
          <div className="investigation-panel__body">
            <EvidenceDrawer evidence={incident.investigation.evidence} onIntent={onIntent} />
            {incident.investigation.steps.map((step, index) =>
              step.state === "current" ? (
                <article className="investigation-card investigation-card--current" key={step.id}>
                  <div className="investigation-card__heading">
                    <h3>{step.label}</h3>
                    {step.status && <StatusChip tone={step.status.tone}>{step.status.label}</StatusChip>}
                  </div>
                  <div className="investigation-skeletons" aria-label="Classification in progress">
                    {step.skeletonWidths?.map((width, skeletonIndex) => <span className={`investigation-skeleton investigation-skeleton--${width}`} key={`${step.id}-${skeletonIndex}`} />)}
                  </div>
                </article>
              ) : (
                <article className={`investigation-card investigation-card--pending investigation-card--pending-${index}`} key={step.id}>
                  <h3>{step.label}</h3>
                  {step.skeletonWidths?.map((width, skeletonIndex) => <span className={`investigation-skeleton investigation-skeleton--${width}`} key={`${step.id}-${skeletonIndex}`} />)}
                </article>
              ),
            )}
          </div>
        </Panel>

        <Panel as="section" className="workflow-rail" aria-labelledby="workflow-title">
          <header className="workflow-rail__header">
            <h2 id="workflow-title">{incident.progressTitle}</h2>
            <p>{incident.progressNotice}</p>
          </header>
          <ol className="workflow-steps">
            {incident.workflowSteps.map((step, index) => (
              <li className={`workflow-step workflow-step--${step.state}`} key={step.label}>
                <span className="workflow-step__number">{step.value}</span>
                <span>{step.label}</span>
                {index < incident.workflowSteps.length - 1 && <span className={`workflow-step__line${step.state === "complete" ? " workflow-step__line--complete" : ""}`} aria-hidden="true" />}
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
