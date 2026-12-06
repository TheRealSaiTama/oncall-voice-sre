"use client";

import type {
  AbstentionConsoleIntent,
  AbstentionConsolePresentationState,
} from "@/lib/presentation/console-state";

import { Button, ConsoleShell, Panel, StatusChip } from "./console-primitives";

type AbstentionConsoleProps = {
  state: AbstentionConsolePresentationState;
  onIntent?: (intent: AbstentionConsoleIntent) => void;
};

export function AbstentionConsole({ state, onIntent }: AbstentionConsoleProps) {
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

  function handleReadOnlyCheck(checkId: string) {
    onIntent?.({
      type: "run-read-only-check",
      payload: { incidentId: incident.id, checkId },
    });
  }

  return (
    <ConsoleShell>
      <header className="topbar">
        <a aria-label={`${state.brandName} console home`} className="brand" href="#incident-console">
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
          <span className="incident-clock abstention-clock">{incident.elapsedTime}</span>
          <span aria-label={state.avatarLabel} className="avatar">{state.avatarInitials}</span>
        </div>
      </header>

      <div className="investigating-grid abstention-grid" id="incident-console">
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
                      {service.pods.map((pod, index) => (
                        <span aria-hidden="true" className={`pod pod--${pod}`} key={`${service.id}-${index}`} />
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

        <Panel as="section" aria-labelledby="voice-call-title" className="voice-call-panel abstention-voice-call-panel">
          <header className="panel__header">
            <h2 id="voice-call-title">Voice call</h2>
            <div className="voice-call-header-status">
              <StatusChip><span className="mono">{voiceCall.transportLabel}</span></StatusChip>
              <StatusChip><span className="mono">{voiceCall.latencyLabel}</span></StatusChip>
            </div>
          </header>
          <div className="voice-orb-section">
            <div aria-hidden="true" className="voice-orb-wrap">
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
          <section aria-labelledby="transcript-title" className="transcript abstention-transcript">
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
                {index === 1 && <p className="abstention-tool mono">{voiceCall.toolActivity}</p>}
              </div>
            ))}
          </section>
        </Panel>

        <Panel as="aside" aria-labelledby="investigation-title" className="investigation-panel abstention-panel">
          <header className="panel__header">
            <h2 id="investigation-title">{investigation.title}</h2>
            <span aria-label={`Investigation status: ${investigation.collectionStatus.label}`} role="status">
              <StatusChip tone={investigation.collectionStatus.tone}><span className="mono">{investigation.collectionStatus.label}</span></StatusChip>
            </span>
          </header>
          <div className="abstention-panel__body">
            <article className="abstention-card abstention-card--agent">
              <div className="abstention-card__heading">
                <h3>{investigation.cardLabel}</h3>
                <StatusChip tone={investigation.noFixStatus.tone}>{investigation.noFixStatus.label}</StatusChip>
              </div>
              <p className="abstention-card__headline">{investigation.headline}</p>
              <div className="abstention-scores">
                {investigation.scores.map((score) => (
                  <div key={score.label}>
                    <div className="abstention-score__label mono"><span>{score.label}</span><span>{score.score.toFixed(2)}</span></div>
                    <div
                      aria-label={`${score.label} classification score ${score.score.toFixed(2)}`}
                      aria-valuemax={1}
                      aria-valuemin={0}
                      aria-valuenow={score.score}
                      className={`abstention-score abstention-score--${score.tone}`}
                      role="progressbar"
                    >
                      <span style={{ width: `${score.score * 100}%` }} />
                    </div>
                  </div>
                ))}
              </div>
              <dl className="abstention-rules mono">
                {investigation.policyRules.map((rule) => (
                  <div key={rule.label}>
                    <dt>rule&nbsp; {rule.label}</dt><dd>{rule.value}</dd><dd className={`abstention-rule--${rule.result}`}>{rule.result}</dd>
                  </div>
                ))}
              </dl>
            </article>

            <article className="abstention-card abstention-card--locked">
              <h3>{investigation.writesLockedTitle}</h3>
              <p>{investigation.writesLockedDetail}</p>
            </article>

            <article className="abstention-card abstention-card--checks">
              <h3>{investigation.readOnlyChecksTitle}</h3>
              <div className="abstention-checks">
                {investigation.readOnlyChecks.map((check) => (
                  <Button key={check.id} onClick={() => handleReadOnlyCheck(check.id)} size="small">
                    <span className="mono">{check.label}</span>
                  </Button>
                ))}
              </div>
              <p>{investigation.readOnlyChecksNotice}</p>
            </article>

            <article className="abstention-card">
              <h3>{investigation.evidenceTitle}</h3>
              <pre>{investigation.evidenceLines.join("\n")}</pre>
            </article>
          </div>
        </Panel>

        <Panel as="section" aria-labelledby="workflow-title" className="workflow-rail abstention-workflow-rail">
          <header className="workflow-rail__header">
            <h2 id="workflow-title">{incident.progressTitle}</h2>
            <StatusChip tone="amber">{incident.progressNotice}</StatusChip>
          </header>
          <ol aria-label="Paused incident workflow progress" className="workflow-steps">
            {incident.workflowSteps.map((step, index) => (
              <li aria-current={step.state === "current" ? "step" : undefined} className={`workflow-step workflow-step--${step.state}`} key={step.label}>
                <span className="workflow-step__number">{step.value}</span>
                <span>{step.label}</span>
                {index < incident.workflowSteps.length - 1 && <span aria-hidden="true" className={`workflow-step__line${step.state === "complete" ? " workflow-step__line--complete" : ""}`} />}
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
