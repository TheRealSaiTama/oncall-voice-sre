import { Button, ConsoleShell, Panel, StatusChip } from "./console-primitives";

const services = [
  {
    name: "web",
    image: "nginx:1.27-alpine",
    status: "Healthy",
    tone: "green" as const,
    detail: "200 OK but /api/orders 502",
    detailTone: "warning",
    pods: ["healthy"],
  },
  {
    name: "orders",
    image: "python:3.12-slim",
    status: "Down",
    tone: "red" as const,
    detail: "orders-…-p7h49 CrashLoopBackOff · restarts 1",
    detailTone: "failure",
    pods: ["failed", "healthy"],
  },
  {
    name: "redis",
    image: "redis:7-alpine",
    status: "Healthy",
    tone: "green" as const,
    detail: "PING +PONG",
    detailTone: "muted",
    pods: ["healthy"],
  },
];

const workflowSteps = [
  { label: "Alert", state: "complete", value: "✓" },
  { label: "Call", state: "complete", value: "✓" },
  { label: "Investigate", state: "current", value: "3" },
  { label: "Propose", state: "upcoming", value: "4" },
  { label: "Consent", state: "upcoming", value: "5" },
  { label: "Apply", state: "upcoming", value: "6" },
  { label: "Verify", state: "upcoming", value: "7" },
];

export function InvestigatingConsole() {
  return (
    <ConsoleShell>
      <header className="topbar">
        <a className="brand" href="#incident-console" aria-label="OnCall Voice SRE console home">
          <span className="brand__mark" aria-hidden="true">OC</span>
          <span>OnCall Voice SRE</span>
        </a>
        <nav className="topnav" aria-label="Primary navigation">
          <a className="topnav__item topnav__item--active" aria-current="page" href="#incident-console">Console</a>
          <a className="topnav__item" href="#incidents">Incidents</a>
          <a className="topnav__item" href="#replays">Replays</a>
          <a className="topnav__item" href="#policy">Policy</a>
        </nav>
        <div className="topbar__status" aria-label="Live incident status">
          <StatusChip><span className="mono">kind-oncall · ns/shop</span></StatusChip>
          <StatusChip tone="green">SIE · 9/9 models</StatusChip>
          <StatusChip tone="green">Voice ready</StatusChip>
          <StatusChip tone="blue">LIVE</StatusChip>
          <StatusChip tone="red"><span className="mono">INC-1205-2222</span></StatusChip>
          <span className="incident-clock investigating-clock">00:00:13</span>
          <span className="avatar" aria-label="Neeraj Kumar">NK</span>
        </div>
      </header>

      <div className="investigating-grid" id="incident-console">
        <aside className="investigating-left-column" aria-label="Incident status">
          <Panel className="investigating-service-map" aria-labelledby="service-map-title">
            <header className="panel__header">
              <h2 id="service-map-title">Service map</h2>
              <span className="investigating-poll-label mono">polled every 2 s</span>
            </header>
            <div className="investigating-service-flow">
              {services.map((service, index) => (
                <div key={service.name}>
                  {index > 0 && <span aria-hidden="true" className={`investigating-service-link${service.name === "redis" ? " investigating-service-link--failure" : ""}`} />}
                  <article className={`investigating-service-card investigating-service-card--${service.tone}`}>
                    <div className="investigating-service-heading">
                      <div>
                        <h3>{service.name}</h3>
                        <p className="mono">{service.image}</p>
                      </div>
                      <StatusChip tone={service.tone}>{service.status}</StatusChip>
                    </div>
                    <div className="pods" aria-label={`${service.name} pod status`}>
                      {service.pods.map((pod, podIndex) => (
                        <span className={`pod pod--${pod}`} key={`${service.name}-${podIndex}`} aria-hidden="true" />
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
              <StatusChip tone="red"><span className="mono">P1</span></StatusChip>
            </header>
            <div className="firing-alert__body">
              <p>orders unavailable for 10 s, CrashLoopBackOff</p>
              <span className="mono">since 20:22:20 · fired 20:22:31</span>
            </div>
          </Panel>
        </aside>

        <Panel as="section" className="voice-call-panel" aria-labelledby="voice-call-title">
          <header className="panel__header">
            <h2 id="voice-call-title">Voice call</h2>
            <div className="voice-call-header-status">
              <StatusChip><span className="mono">WebRTC · 48 kHz</span></StatusChip>
              <StatusChip><span className="mono">turn latency 0.9 s</span></StatusChip>
            </div>
          </header>
          <div className="voice-orb-section">
            <div className="voice-orb-wrap" aria-hidden="true">
              <span className="voice-orb-ring voice-orb-ring--near" />
              <span className="voice-orb-ring voice-orb-ring--mid" />
              <span className="voice-orb-ring voice-orb-ring--far" />
              <span className="voice-orb" />
            </div>
            <p className="voice-orb-state">Thinking · running a tool</p>
            <p className="voice-orb-summary">Reading pods, events, logs and the last rollout</p>
          </div>
          <div className="voice-call-controls" aria-label="Voice call controls">
            <Button size="small" aria-label="Mute microphone">🎙 Mute</Button>
            <Button size="small">EN subtitles: on</Button>
            <Button size="small" variant="danger" aria-label="Hang up call">☏ Hang up</Button>
          </div>
          <section className="transcript" aria-labelledby="transcript-title">
            <header className="transcript__header">
              <h2 id="transcript-title">Live transcript</h2>
              <span>Mic on · Hinglish (hi-IN) · Sarvam TTS</span>
            </header>
            <div className="transcript-message">
              <span className="transcript-speaker transcript-speaker--agent" aria-label="OnCall agent">AI</span>
              <div>
                <p className="transcript-meta">OnCall agent · 20:22:32</p>
                <p className="transcript-bubble">Namaste Neeraj. <strong>orders</strong> service down hai, 10 second se CrashLoopBackOff mein hai. Main check kar raha hoon, ek second.<span>orders is down, crash-looping for 10 s. Checking now.</span></p>
              </div>
            </div>
            <div className="transcript-message">
              <span className="transcript-speaker transcript-speaker--engineer" aria-label="Neeraj">NK</span>
              <div>
                <p className="transcript-meta">Neeraj (on-call) · 20:22:35</p>
                <p className="transcript-bubble">Haan bolo, kya hua?<span>Yes, tell me, what happened?</span></p>
              </div>
            </div>
            <p className="investigating-tool mono">◌ investigate(deployment=&quot;orders&quot;) · running 1.4 s</p>
          </section>
        </Panel>

        <Panel as="aside" className="investigation-panel" aria-labelledby="investigation-title">
          <header className="panel__header">
            <h2 id="investigation-title">Investigation</h2>
            <StatusChip tone="amber"><span className="mono">D7F3A1 · in progress</span></StatusChip>
          </header>
          <div className="investigation-panel__body">
            <article className="investigation-card investigation-card--complete">
              <div className="investigation-card__heading">
                <h3>① Evidence collected</h3>
                <span className="mono">1.2 s</span>
              </div>
              <div className="investigation-evidence-tags">
                <StatusChip><span className="mono">2 pods</span></StatusChip>
                <StatusChip><span className="mono">14 events</span></StatusChip>
                <StatusChip><span className="mono">40 log lines</span></StatusChip>
                <StatusChip><span className="mono">rollout history</span></StatusChip>
                <StatusChip><span className="mono">config drift vs last-good</span></StatusChip>
              </div>
              <pre className="investigation-code">k8s reasons: <mark>OOMKilled</mark>, CrashLoopBackOff; exit codes: [<mark>137</mark>]{"\n"}memory limit 128Mi; image python:3.12-slim</pre>
            </article>
            <article className="investigation-card investigation-card--current">
              <div className="investigation-card__heading">
                <h3>② Failure type · SIE GLiClass</h3>
                <StatusChip tone="amber">classifying…</StatusChip>
              </div>
              <div className="investigation-skeletons" aria-label="Classification in progress">
                <span /><span /><span />
              </div>
            </article>
            {[
              ["③ Root error line · Qwen3-Reranker", "wide"],
              ["④ Key values · GLiNER", "medium"],
              ["⑤ Runbook & postmortem · bge-m3 + rerank", "large"],
              ["⑥ Proposed fix", "short"],
            ].map(([label, width], index) => (
              <article className={`investigation-card investigation-card--pending investigation-card--pending-${index + 1}`} key={label}>
                <h3>{label}</h3>
                <span className={`investigation-skeleton investigation-skeleton--${width}`} />
              </article>
            ))}
          </div>
        </Panel>

        <Panel as="section" className="workflow-rail" aria-labelledby="workflow-title">
          <header className="workflow-rail__header">
            <h2 id="workflow-title">Incident progress</h2>
            <p>Writes are locked until you say yes · every step lands in <span className="mono">runs/audit.jsonl</span></p>
          </header>
          <ol className="workflow-steps">
            {workflowSteps.map((step, index) => (
              <li className={`workflow-step workflow-step--${step.state}`} key={step.label}>
                <span className="workflow-step__number">{step.value}</span>
                <span>{step.label}</span>
                {index < workflowSteps.length - 1 && <span className={`workflow-step__line${step.state === "complete" ? " workflow-step__line--complete" : ""}`} aria-hidden="true" />}
              </li>
            ))}
          </ol>
          <dl className="workflow-metrics">
            <div><dt>Alert → call</dt><dd className="mono">1.1 s</dd></div>
            <div><dt>Time in incident</dt><dd className="mono">13 s</dd></div>
            <div><dt>Tool calls</dt><dd className="mono">1</dd></div>
            <div><dt>Blocked requests</dt><dd className="mono">0</dd></div>
          </dl>
        </Panel>
      </div>
    </ConsoleShell>
  );
}
