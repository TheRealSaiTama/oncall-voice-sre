import { Fragment } from "react";

import { IncomingCallOverlay } from "@/components/console/incoming-call-overlay";
import {
  Button,
  ConsoleShell,
  Panel,
  ServiceCard,
  StatusChip,
} from "@/components/console/console-primitives";
import { s02LocalPresentationProvider } from "@/lib/presentation/s02-local-provider";

export default function Home() {
  const state = s02LocalPresentationProvider.getState();
  const { standby } = state;

  return (
    <>
      <div aria-hidden="true" className="incoming-call-context" inert>
        <ConsoleShell>
      <header className="topbar">
        <a className="brand" href="#console" aria-label={`${standby.brandName} console home`}>
          <span className="brand__mark" aria-hidden="true">OC</span>
          <span>{standby.brandName}</span>
        </a>
        <nav className="topnav" aria-label="Primary navigation">
          {standby.navigation.map((item) => (
            <a
              aria-current={item.isActive ? "page" : undefined}
              className={`topnav__item${item.isActive ? " topnav__item--active" : ""}`}
              href={item.href}
              key={item.label}
            >
              {item.label}
            </a>
          ))}
        </nav>
        <div className="topbar__status" aria-label="Console status">
          <StatusChip><span className="mono">{standby.environment}</span></StatusChip>
          {standby.consoleStatuses.map((status) => (
            <StatusChip key={status.label} tone={status.tone}>{status.label}</StatusChip>
          ))}
          <span className="incident-clock">{standby.incidentStatus}</span>
          <span className="avatar" aria-label={standby.avatarLabel}>{standby.avatarInitials}</span>
        </div>
      </header>

      <div className="console-grid" id="console">
        <section className="content-column" aria-label="Standby console">
          <Panel className="service-map" aria-labelledby="service-map-title">
            <header className="panel__header">
              <h2 id="service-map-title">{standby.serviceMapTitle}</h2>
              <div className="panel__header-meta">
                <StatusChip tone={standby.serviceLevelSummary.tone}>{standby.serviceLevelSummary.label}</StatusChip>
                <StatusChip><span className="mono">{standby.updatedLabel}</span></StatusChip>
              </div>
            </header>
            <div className="service-map__flow">
              {state.services.map((service, index) => (
                <Fragment key={service.id}>
                  {index > 0 && (
                    <span
                      aria-hidden="true"
                      className={`service-link${service.status.tone === "red" ? " service-link--red" : index > 1 ? " service-link--neutral" : ""}`}
                    />
                  )}
                  <ServiceCard
                    detail={service.detail}
                    image={service.image}
                    name={service.name}
                    replicas={service.replicas}
                    status={service.status}
                  />
                </Fragment>
              ))}
            </div>
          </Panel>

          <div className="bottom-grid">
            <Panel className="incidents-panel" id="recent-incidents" aria-labelledby="recent-incidents-title">
              <header className="panel__header">
                <h2 id="recent-incidents-title">{standby.recentIncidentsTitle}</h2>
                <span className="panel__source">{standby.recentIncidentsSource}</span>
              </header>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr><th>Fault</th><th>Detect</th><th>Outcome</th><th>Checks</th><th><span className="sr-only">Replay</span></th></tr>
                  </thead>
                  <tbody>
                    {standby.recentIncidents.map((incident) => (
                      <tr key={incident.id}>
                        <td className="mono incident-name">{incident.fault}</td>
                        <td className="mono">{incident.detectionTime}</td>
                        <td><StatusChip tone={incident.outcome.tone}>{incident.outcome.label}</StatusChip></td>
                        <td className="checks">{incident.checksSummary}</td>
                        <td><Button size="small">{incident.replayLabel}</Button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <footer className="incidents-panel__summary">
                <span>{standby.smokeSuiteLabel} <strong>{standby.smokeSuiteResult}</strong></span>
                <StatusChip tone={standby.evaluationStatus.tone}>{standby.evaluationStatus.label}</StatusChip>
              </footer>
            </Panel>

            <Panel as="aside" className="readiness-panel" aria-labelledby="readiness-title">
              <header className="panel__header"><h2 id="readiness-title">{standby.readiness.title}</h2></header>
              <div className="readiness-panel__body">
                <div className="readiness-keys">
                  {standby.readiness.checks.map((check) => (
                    <StatusChip key={check.label} tone={check.tone}>{check.label}</StatusChip>
                  ))}
                </div>
                <dl className="model-list">
                  {standby.readiness.models.map((model) => (
                    <div key={model.label}>
                      <dt>{model.label}</dt>
                      <dd className="mono">{model.model} <span aria-label={model.status.label}>●</span></dd>
                    </div>
                  ))}
                </dl>
                <p className="readiness-note">
                  {standby.readiness.note.prefix} <span className="mono">{standby.readiness.note.command}</span>{standby.readiness.note.suffix}
                </p>
              </div>
            </Panel>
          </div>
        </section>

        <Panel as="aside" className="chaos-panel" aria-labelledby="chaos-title">
          <header className="panel__header">
            <h2 id="chaos-title">{standby.chaosLabTitle}</h2>
            <StatusChip tone={standby.chaosLabStatus.tone}>{standby.chaosLabStatus.label}</StatusChip>
            <Button className="chaos-panel__reset" size="small">{standby.resetLabel}</Button>
          </header>
          <div className="chaos-panel__cards">
            {standby.chaosScenarios.map((scenario) => (
              <article className="chaos-card" key={scenario.id}>
                <div className="chaos-card__header">
                  <h3 className="mono">{scenario.name}</h3>
                  <StatusChip><span className="mono">{scenario.service}</span></StatusChip>
                </div>
                <p>{scenario.description}</p>
                <span>{scenario.expectedOutcome}</span>
                <div className="chaos-card__actions">
                  <Button size="small" variant="danger">{standby.injectLabel}</Button>
                  <Button size="small">{standby.detailsLabel}</Button>
                </div>
              </article>
            ))}
          </div>
          <section className="demo-guidance" aria-labelledby="demo-guidance-title">
            <h2 id="demo-guidance-title">{standby.demoGuidanceTitle}</h2>
            <p>{standby.demoGuidancePrefix} <span className="mono">{standby.demoGuidanceActor}</span>{standby.demoGuidanceSuffix}</p>
            <div>
              <Button size="small" variant="primary">{standby.startTestCallLabel}</Button>
              <span>{standby.startTestCallHint}</span>
            </div>
          </section>
        </Panel>
      </div>
      </ConsoleShell>
      </div>
      <IncomingCallOverlay call={state.incomingCall} />
    </>
  );
}
