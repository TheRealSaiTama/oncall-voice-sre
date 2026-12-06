"use client";

import type {
  ReportConsoleIntent,
  ReportConsolePresentationState,
} from "@/lib/presentation/console-state";

import { Button, ConsoleShell, Panel, StatusChip } from "./console-primitives";

type IncidentReportConsoleProps = {
  state: ReportConsolePresentationState;
  onIntent?: (intent: ReportConsoleIntent) => void;
};

export function IncidentReportConsole({ state, onIntent }: IncidentReportConsoleProps) {
  const { report } = state;

  function handlePostmortem() {
    onIntent?.({ type: "view-postmortem", payload: { incidentId: state.incidentId } });
  }

  function handleAudit() {
    onIntent?.({ type: "view-audit", payload: { incidentId: state.incidentId } });
  }

  function handleReplay() {
    onIntent?.({ type: "select-replay", payload: { incidentId: state.incidentId } });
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
            >
              {item.label}
            </a>
          ))}
        </nav>
        <div aria-label="Resolved incident status" className="topbar__status">
          <StatusChip><span className="mono">{state.environment}</span></StatusChip>
          {state.consoleStatuses.map((status) => (
            <StatusChip key={status.label} tone={status.tone}>{status.label}</StatusChip>
          ))}
          <span className="incident-clock report-clock">{report.resolvedDuration}</span>
          <span aria-label={state.avatarLabel} className="avatar">{state.avatarInitials}</span>
        </div>
      </header>

      <div className="report-layout" id="incident-console">
        <section aria-labelledby="report-title" className="report-banner">
          <div>
            <div className="report-banner__meta">
              <StatusChip tone={report.status.tone}>{report.status.label}</StatusChip>
              <span className="mono">{state.incidentId} · {report.date}</span>
            </div>
            <h1 id="report-title">{report.headline}</h1>
          </div>
          <div aria-label="Report actions" className="report-actions">
            <Button onClick={handlePostmortem}>{report.actions.postmortemLabel}</Button>
            <Button onClick={handleAudit}>{report.actions.auditLabel}</Button>
            <Button onClick={handleReplay} variant="primary">{report.actions.replayLabel}</Button>
          </div>
        </section>

        <dl aria-label="Incident outcome metrics" className="report-metrics">
          {report.metrics.map((metric) => (
            <div className={`report-metric report-metric--${metric.tone}`} key={metric.label}>
              <dt>{metric.label}</dt>
              <dd>{metric.value}</dd>
              <p>{metric.detail}</p>
            </div>
          ))}
        </dl>

        <div className="report-content">
          <Panel aria-labelledby="timeline-title" className="report-timeline-panel">
            <header className="panel__header">
              <h2 id="timeline-title">{report.timelineTitle}</h2>
              <div aria-label="Timeline controls" className="panel__header-meta">
                {report.timelineControls.map((control) => <span className="button button--small" key={control}>{control}</span>)}
              </div>
            </header>
            <ol className="report-timeline">
              {report.timeline.map((event, index) => (
                <li className="report-timeline__event" key={event.id}>
                  <time className="mono">{event.timestamp}</time>
                  <span aria-hidden="true" className={`report-timeline__track report-timeline__track--${event.tone}`}>
                    <i />
                    {index < report.timeline.length - 1 && <b />}
                  </span>
                  <div>
                    <div className="report-timeline__event-meta">
                      <strong className="mono">{event.event}</strong>
                      <StatusChip><span className="mono">{event.actor}</span></StatusChip>
                    </div>
                    <p>{event.detail}</p>
                  </div>
                </li>
              ))}
            </ol>
          </Panel>

          <aside className="report-details">
            <Panel aria-labelledby="summary-title">
              <header className="panel__header">
                <h2 id="summary-title">Summary</h2>
                <span className="report-summary-source mono">{report.summarySource}</span>
              </header>
              <p className="report-summary">{report.summary}</p>
            </Panel>

            <Panel aria-labelledby="root-cause-title">
              <header className="panel__header"><h2 id="root-cause-title">{report.rootCauseTitle}</h2></header>
              <div className="report-fix">
                <p><span className="report-fix__removed mono">{report.removedSetting}</span><span className="mono">{report.removedDetail}</span></p>
                <p><span className="report-fix__applied mono">{report.appliedSetting}</span><span className="mono">{report.appliedDetail}</span></p>
                <div className="report-references">
                  {report.references.map((reference) => <span className="report-reference-tag mono" key={reference}>{reference}</span>)}
                </div>
              </div>
            </Panel>

            <Panel aria-labelledby="follow-ups-title">
              <header className="panel__header"><h2 id="follow-ups-title">Follow-ups</h2></header>
              <ul className="report-follow-ups">
                {report.followUps.map((followUp) => <li key={followUp}>☐ {followUp}</li>)}
              </ul>
            </Panel>
          </aside>
        </div>
      </div>
    </ConsoleShell>
  );
}
