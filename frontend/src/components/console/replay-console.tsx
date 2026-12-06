'use client';

import { useState } from "react";

import type {
  ReplayConsoleIntent,
  ReplayConsolePresentationState,
  ReplayPlaybackSpeed,
  ReplaySeekDestination,
} from "@/lib/presentation/console-state";

import { Button, ConsoleShell, Panel, StatusChip } from "./console-primitives";

type ReplayConsoleProps = {
  state: ReplayConsolePresentationState;
  onIntent?: (intent: ReplayConsoleIntent) => void;
};

export function ReplayConsole({ state, onIntent }: ReplayConsoleProps) {
  const { replay } = state;
  const initialSpeed = replay.speedControls.find((control) => control.isSelected)?.speed
    ?? replay.speedControls[0].speed;
  const initialRunId = replay.runs.find((run) => run.isSelected)?.id ?? replay.runs[0].id;
  const [selectedRunId, setSelectedRunId] = useState(initialRunId);
  const [playbackSpeed, setPlaybackSpeed] = useState<ReplayPlaybackSpeed>(initialSpeed);
  const [isPlaying, setIsPlaying] = useState(replay.isPlaying);
  const [progressPercent, setProgressPercent] = useState(replay.progressPercent);

  const selectedRun = replay.runs.find((run) => run.id === selectedRunId) ?? replay.runs[0];
  const currentMarker = replay.timelineMarkers.find(
    (marker) => marker.positionPercent === progressPercent,
  );
  const playbackState = isPlaying ? "playing" : "paused";
  const eventLabel = currentMarker?.label ?? "between recorded events";

  function selectRun(replayId: string) {
    setSelectedRunId(replayId);
    setPlaybackSpeed(initialSpeed);
    setIsPlaying(replay.isPlaying);
    setProgressPercent(replay.progressPercent);
    onIntent?.({ type: "select-replay", payload: { replayId } });
  }

  function selectSpeed(speed: ReplayPlaybackSpeed) {
    setPlaybackSpeed(speed);
    onIntent?.({ type: "set-replay-speed", payload: { replayId: selectedRun.id, speed } });
  }

  function togglePlayback() {
    const nextIsPlaying = !isPlaying;
    setIsPlaying(nextIsPlaying);
    onIntent?.(
      nextIsPlaying
        ? { type: "play-replay", payload: { replayId: selectedRun.id, speed: playbackSpeed } }
        : { type: "pause-replay", payload: { replayId: selectedRun.id } },
    );
  }

  function seek(destination: ReplaySeekDestination, positionPercent: number) {
    setProgressPercent(positionPercent);
    onIntent?.({
      type: "seek-replay",
      payload: { replayId: selectedRun.id, destination, positionPercent },
    });
  }

  function seekPrevious() {
    const previousMarker = [...replay.timelineMarkers]
      .reverse()
      .find((marker) => marker.positionPercent < progressPercent);

    seek("previous-event", previousMarker?.positionPercent ?? 0);
  }

  function seekNext() {
    const nextMarker = replay.timelineMarkers.find(
      (marker) => marker.positionPercent > progressPercent,
    );

    seek("next-event", nextMarker?.positionPercent ?? 100);
  }

  return (
    <ConsoleShell>
      <header className="topbar">
        <a aria-label={`${state.brandName} console home`} className="brand" href="#replay-console">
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
        <div aria-label="Replay environment status" className="topbar__status">
          <StatusChip><span className="mono">{state.environment}</span></StatusChip>
          {state.consoleStatuses.map((status) => (
            <StatusChip key={status.label} tone={status.tone}>{status.label}</StatusChip>
          ))}
          <StatusChip tone="violet">{replay.statusLabel}</StatusChip>
          <span className="incident-clock replay-clock">{replay.clockLabel}</span>
          <span aria-label={state.avatarLabel} className="avatar">{state.avatarInitials}</span>
        </div>
      </header>

      <div className="replay-layout" id="replay-console">
        <Panel as="aside" aria-labelledby="recorded-runs-title" className="recorded-runs-panel">
          <header className="panel__header">
            <h2 id="recorded-runs-title">{replay.recordedRunsTitle}</h2>
            <span className="panel__header-meta"><StatusChip><span className="mono">{replay.runs.length}</span></StatusChip></span>
          </header>
          <ol className="recorded-runs-list">
            {replay.runs.map((run) => {
              const isSelected = run.id === selectedRunId;

              return (
                <li key={run.id}>
                  <button
                    aria-current={isSelected ? "true" : undefined}
                    aria-label={`Select recorded run ${run.label}, ${run.dateLabel}`}
                    aria-pressed={isSelected}
                    className={`recorded-run${isSelected ? " recorded-run--selected" : ""}`}
                    onClick={() => selectRun(run.id)}
                    type="button"
                  >
                    <span className="recorded-run__heading">
                      <strong className="mono">{run.label}</strong>
                      <StatusChip tone={run.outcome.tone}>{run.outcome.label}</StatusChip>
                    </span>
                    <span className="recorded-run__meta">
                      <span>{run.dateLabel}</span><span className="mono">{run.durationLabel}</span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ol>
          <p className="recorded-runs-source">{replay.runsSourcePrefix} <span className="mono">{replay.runsAuditSource}</span> {replay.runsSourceJoiner} <span className="mono">{replay.runsCallSource}</span>. {replay.runsSourceSuffix}</p>
        </Panel>

        <section aria-labelledby="replay-title" className="replay-detail-column">
          <Panel className="replay-player-panel">
            <div className="replay-player__header">
              <div>
                <div className="replay-player__meta">
                  <StatusChip tone="violet">{replay.statusLabel}</StatusChip>
                  <h1 className="mono" id="replay-title">{replay.title}</h1>
                </div>
                <p>{replay.description}</p>
              </div>
              <div aria-label="Replay speed controls" className="replay-speed-controls">
                {replay.speedControls.map((control) => {
                  const isSelected = control.speed === playbackSpeed;

                  return (
                    <Button
                      aria-label={`Set replay speed to ${control.label}`}
                      aria-pressed={isSelected}
                      className={isSelected ? "replay-speed-control--selected" : undefined}
                      key={control.label}
                      onClick={() => selectSpeed(control.speed)}
                      size="small"
                      variant={isSelected ? "primary" : "default"}
                    >
                      {control.label}
                    </Button>
                  );
                })}
                <Button onClick={() => seek("verify", 98)} size="small">{replay.jumpLabel}</Button>
              </div>
            </div>

            <div
              aria-label={`${replay.clockLabel} replay progress`}
              aria-valuemax={100}
              aria-valuemin={0}
              aria-valuenow={progressPercent}
              className="replay-timeline"
              role="progressbar"
            >
              <span className="replay-timeline__track" />
              <span className="replay-timeline__elapsed" style={{ width: `${progressPercent}%` }} />
              {replay.timelineMarkers.map((marker) => (
                <span
                  className={`replay-timeline__marker replay-timeline__marker--${marker.tone} replay-timeline__marker--${marker.labelPosition}`}
                  key={marker.id}
                  style={{ left: `${marker.positionPercent}%` }}
                >
                  <i aria-hidden="true" />
                  <span className="mono">{marker.label}</span>
                </span>
              ))}
            </div>

            <div aria-label="Read-only replay transport controls" className="replay-transport-controls">
              <Button aria-label="Previous replay event" onClick={seekPrevious}>{replay.previousLabel}</Button>
              <Button
                aria-label={isPlaying ? "Pause replay" : "Play replay"}
                className="replay-transport-controls__primary"
                onClick={togglePlayback}
                variant="primary"
              >
                {isPlaying ? replay.pauseLabel : replay.playLabel}
              </Button>
              <Button aria-label="Next replay event" onClick={seekNext}>{replay.nextLabel}</Button>
            </div>
            <p aria-label="Replay presentation state" className="replay-presentation-state" role="status">
              {selectedRun.label} at {eventLabel} · {playbackSpeed}× · {playbackState}
            </p>
            <p className="replay-read-only-notice" role="status">{replay.readOnlyNotice}</p>
          </Panel>

          <Panel aria-labelledby="console-preview-title" className="replay-preview-panel">
            <header className="replay-preview-panel__header">
              <h2 id="console-preview-title">{replay.preview.title}</h2>
              <Button size="small">{replay.preview.fullScreenLabel}</Button>
            </header>
            <div className="replay-preview-grid">
              <section aria-labelledby="preview-service-map-title" className="replay-preview-card replay-preview-services">
                <h3 id="preview-service-map-title">{replay.preview.serviceMapTitle}</h3>
                {replay.preview.services.map((service) => (
                  <article className={`replay-preview-service replay-preview-service--${service.status.tone}`} key={service.id}>
                    <strong>{service.name}</strong>
                    <span aria-label={`${service.name} pods`} className="replay-preview-pods">
                      {service.pods.map((pod, index) => <i aria-hidden="true" className={`pod pod--${pod}`} key={index} />)}
                    </span>
                  </article>
                ))}
              </section>

              <section aria-labelledby="audit-events-title" className="replay-preview-card replay-preview-audit">
                <h3 id="audit-events-title">{replay.preview.auditTitle}</h3>
                <pre>{replay.preview.auditEvents}</pre>
                <p>{replay.preview.transcriptNotice}</p>
              </section>

              <section aria-labelledby="proposed-fix-title" className="replay-preview-card replay-preview-fix">
                <h3 id="proposed-fix-title">{replay.preview.proposedFix.title}</h3>
                <p className="mono">{replay.preview.proposedFix.command}</p>
                <StatusChip tone={replay.preview.proposedFix.approval.tone}>{replay.preview.proposedFix.approval.label}</StatusChip>
              </section>
            </div>

            <section aria-labelledby="replay-workflow-title" className="replay-workflow-rail">
              <h3 id="replay-workflow-title">{replay.workflow.title}</h3>
              <ol aria-label="Incident progress at replay playhead" className="replay-workflow-steps">
                {replay.workflow.steps.map((step, index) => (
                  <li className={`replay-workflow-step replay-workflow-step--${step.state}`} key={step.label}>
                    <span className="replay-workflow-step__number">{step.value}</span>
                    <span>{step.label}</span>
                    {index < replay.workflow.steps.length - 1 && <i aria-hidden="true" className={`replay-workflow-step__line replay-workflow-step__line--${step.state}`} />}
                  </li>
                ))}
              </ol>
            </section>
          </Panel>
        </section>
      </div>
    </ConsoleShell>
  );
}
