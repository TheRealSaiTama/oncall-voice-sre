"use client";

import type {
  VerificationConsoleIntent,
  VerificationConsolePresentationState,
} from "@/lib/presentation/console-state";

import { Button, ConsoleShell, Panel, StatusChip } from "./console-primitives";

type VerifyingConsoleProps = {
  state: VerificationConsolePresentationState;
  onIntent?: (intent: VerificationConsoleIntent) => void;
};

export function VerifyingConsole({ state, onIntent }: VerifyingConsoleProps) {
  const { incident } = state;
  const { verification, voiceCall } = incident;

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
          <span className="incident-clock verifying-clock">{incident.elapsedTime}</span>
          <span aria-label={state.avatarLabel} className="avatar">{state.avatarInitials}</span>
        </div>
      </header>

      <div className="investigating-grid verifying-grid" id="incident-console">
        <aside aria-label="Verification status" className="investigating-left-column">
          <Panel aria-labelledby="service-map-title" className="investigating-service-map">
            <header className="panel__header">
              <h2 id="service-map-title">Service map</h2>
              <span className="investigating-poll-label mono">{incident.pollLabel}</span>
            </header>
            <div className="investigating-service-flow">
              {state.services.map((service, index) => (
                <div key={service.id}>
                  {index > 0 && <span aria-hidden="true" className="investigating-service-link" />}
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

          <Panel aria-labelledby="pod-restarts-title" className="verification-restarts-panel">
            <header className="panel__header"><h2 id="pod-restarts-title">{verification.podRestartWindow.title}</h2></header>
            <div className="verification-restarts-panel__body">
              {verification.podRestartWindow.podResults.map((pod) => (
                <div className="verification-restart-row" key={pod.podName}>
                  <span className="mono">{pod.podName}</span><strong className="mono">{pod.result}</strong>
                </div>
              ))}
              <div
                aria-label="Pod restart window progress"
                aria-valuemax={100}
                aria-valuemin={0}
                aria-valuenow={verification.podRestartWindow.progressPercent}
                className={`verification-progress verification-progress--${verification.podRestartWindow.status}`}
                role="progressbar"
              >
                <span style={{ width: `${verification.podRestartWindow.progressPercent}%` }} />
              </div>
              <p>{verification.podRestartWindow.completionLabel}</p>
            </div>
          </Panel>
        </aside>

        <Panel as="section" aria-labelledby="voice-call-title" className="voice-call-panel verifying-voice-call-panel">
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
          <section aria-labelledby="transcript-title" className="transcript verifying-transcript">
            <header className="transcript__header">
              <h2 id="transcript-title">{voiceCall.transcriptLabel}</h2><span>{voiceCall.transcriptContext}</span>
            </header>
            {incident.transcript.map((turn, index) => (
              <div key={turn.id}>
                <div className="transcript-message">
                  <span aria-label={turn.speakerLabel} className={`transcript-speaker transcript-speaker--${turn.speaker}`}>{turn.speakerInitials}</span>
                  <div><p className="transcript-meta">{turn.speakerLabel} · {turn.timestamp}</p><p className="transcript-bubble">{turn.text}{turn.translation && <span>{turn.translation}</span>}</p></div>
                </div>
                {index === 0 && <p className="verification-tool verification-tool--complete mono">✓ apply_fix(P52B45) · approved · dry-run ✓ · applied</p>}
                {index === 1 && <p className="verification-tool mono">◌ verify(deployment=&quot;orders&quot;) · SLO probe 13/20</p>}
              </div>
            ))}
          </section>
        </Panel>

        <Panel as="aside" aria-labelledby="verification-title" className="investigation-panel verification-panel">
          <header className="panel__header">
            <h2 id="verification-title">{verification.title}</h2>
            <span aria-label={`Verification status: ${verification.status.label}`} role="status"><StatusChip tone={verification.status.tone}>{verification.status.label}</StatusChip></span>
          </header>
          <div className="verification-panel__body">
            <article className="verification-card verification-card--consent">
              <div className="verification-card__heading"><h3>Consent · {verification.consentId}</h3><StatusChip tone={verification.consentStatus.tone}>{verification.consentStatus.label}</StatusChip></div>
              <p>“{verification.consentVerdict.split(" → ")[0]}” <span>→ verdict</span> <strong>yes</strong></p>
              <div className="verification-tags"><StatusChip><span className="mono">{verification.patchHash}</span></StatusChip><StatusChip><span className="mono">{verification.consentActor}</span></StatusChip><StatusChip><span className="mono">{verification.consentTimestamp}</span></StatusChip></div>
            </article>
            <article className="verification-card verification-card--change">
              <h3>Applied change</h3><pre>{verification.appliedChange.map((command) => <span key={command}>{command}{"\n"}</span>)}</pre>
            </article>
            <article className="verification-card verification-card--checks">
              <h3>Health checks · verify.py</h3>
              <ul>{verification.healthChecks.map((check) => <li
                aria-label={`Health check: ${check.label}. Status: ${check.status}. Value: ${check.value}.`}
                key={check.label}
              ><span><b className={check.status === "complete" ? "verification-check--complete" : "verification-check--running"}>{check.status === "complete" ? "✓" : "◔"}</b>{check.label}</span><span className="mono">{check.value}</span></li>)}</ul>
              <p>{verification.recoveryNotice}</p>
            </article>
          </div>
        </Panel>

        <Panel as="section" aria-labelledby="slo-probe-title" className="verification-workflow">
          <div className="verification-probe"><header><h2 id="slo-probe-title">{verification.sloProbe.title}</h2><p>{verification.sloProbe.threshold}</p></header>
            <div
              aria-label={`${verification.sloProbe.completedRequests} of ${verification.sloProbe.totalRequests} SLO requests complete`}
              aria-valuemax={verification.sloProbe.totalRequests}
              aria-valuemin={0}
              aria-valuenow={verification.sloProbe.completedRequests}
              className="verification-probe__requests"
              role="progressbar"
            >
              {Array.from({ length: verification.sloProbe.totalRequests }, (_, index) => <span className={index < verification.sloProbe.completedRequests ? "complete" : index === verification.sloProbe.completedRequests ? "current" : "pending"} key={index} />)}
            </div>
            <ol aria-label="Incident workflow progress" className="workflow-steps">
              {incident.workflowSteps.map((step, index) => <li aria-current={step.state === "current" ? "step" : undefined} className={`workflow-step workflow-step--${step.state}`} key={step.label}><span className="workflow-step__number">{step.value}</span><span>{step.label}</span>{index < incident.workflowSteps.length - 1 && <span aria-hidden="true" className={`workflow-step__line${step.state === "complete" ? " workflow-step__line--complete" : ""}`} />}</li>)}
            </ol>
          </div>
          <dl className="verification-metrics">
            {verification.sloProbe.metrics.map((metric) => (
              <div className={`verification-metric verification-metric--${metric.tone}`} key={metric.label}>
                <dt>{metric.label}</dt>
                <dd>{metric.value}</dd>
                {metric.progressPercent !== undefined && (
                  <span
                    aria-label={`${metric.label} threshold usage`}
                    aria-valuemax={100}
                    aria-valuemin={0}
                    aria-valuenow={metric.progressPercent}
                    role="progressbar"
                  >
                    <i style={{ width: `${metric.progressPercent}%` }} />
                  </span>
                )}
              </div>
            ))}
          </dl>
        </Panel>
      </div>
    </ConsoleShell>
  );
}
