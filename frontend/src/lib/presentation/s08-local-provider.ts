import type {
  ConsolePresentationProvider,
  ReplayConsolePresentationState,
} from "./console-state";

const s08PresentationState = {
  activeView: "replay",
  workflowStage: "replay",
  brandName: "OnCall Voice SRE",
  avatarLabel: "Neeraj Kumar",
  avatarInitials: "NK",
  navigation: [
    { label: "Console", href: "#incident-console", isActive: false },
    { label: "Incidents", href: "#incidents", isActive: false },
    { label: "Replays", href: "#replay-console", isActive: true },
    { label: "Policy", href: "#policy", isActive: false },
  ],
  environment: "kind-oncall · ns/shop",
  consoleStatuses: [
    { label: "SIE · 9/9 models", tone: "green" },
    { label: "Voice ready", tone: "green" },
  ],
  services: [],
  replay: {
    statusLabel: "REPLAY · not live",
    clockLabel: "REPLAY 00:00:13 / 00:00:35",
    recordedRunsTitle: "Recorded runs",
    runs: [
      { id: "oomkilled-2026-12-05-2022", label: "oomkilled", outcome: { label: "healed", tone: "green" }, dateLabel: "5 Dec · 20:22", durationLabel: "24.2 s", isSelected: true },
      { id: "oomkilled-2026-12-05-2013", label: "oomkilled", outcome: { label: "healed", tone: "green" }, dateLabel: "5 Dec · 20:13", durationLabel: "25.8 s", isSelected: false },
      { id: "crashloop-config-smoke", label: "crashloop_config", outcome: { label: "healed", tone: "green" }, dateLabel: "5 Dec · smoke", durationLabel: "—", isSelected: false },
      { id: "bad-probe-smoke", label: "bad_probe", outcome: { label: "healed", tone: "green" }, dateLabel: "5 Dec · smoke", durationLabel: "—", isSelected: false },
      { id: "bad-image-smoke", label: "bad_image", outcome: { label: "healed", tone: "green" }, dateLabel: "5 Dec · smoke", durationLabel: "—", isSelected: false },
      { id: "missing-secret-smoke", label: "missing_secret", outcome: { label: "healed", tone: "green" }, dateLabel: "5 Dec · smoke", durationLabel: "—", isSelected: false },
      { id: "dependency-down-smoke", label: "dependency_down", outcome: { label: "healed", tone: "green" }, dateLabel: "5 Dec · smoke", durationLabel: "—", isSelected: false },
      { id: "policy-suite-2026-12-05-2021", label: "policy suite", outcome: { label: "passed", tone: "green" }, dateLabel: "5 Dec · 20:21", durationLabel: "11 blocked", isSelected: false },
    ],
    runsSourcePrefix: "Built from",
    runsAuditSource: "runs/audit.jsonl",
    runsSourceJoiner: "and",
    runsCallSource: "runs/call-*.jsonl",
    runsSourceSuffix: "Nothing here is generated.",
    title: "oomkilled · 5 Dec 2026 20:22:20",
    description: "Plays the recorded events through the same console screens (S03 to S06). Every screen shows the purple REPLAY badge.",
    speedControls: [
      { label: "0.5×", isSelected: false },
      { label: "1×", isSelected: true },
      { label: "2×", isSelected: false },
    ],
    jumpLabel: "⏭ Jump to verify",
    previousLabel: "⏮",
    pauseLabel: "⏸",
    nextLabel: "⏭",
    progressPercent: 38,
    readOnlyNotice: "Read-only review. Playback cannot apply a patch or alter a live incident.",
    timelineMarkers: [
      { id: "inject", label: "inject", positionPercent: 1, tone: "amber", labelPosition: "below" },
      { id: "alert", label: "alert", positionPercent: 32, tone: "red", labelPosition: "above" },
      { id: "proposed-approved", label: "proposed + approved", positionPercent: 37.5, tone: "orange", labelPosition: "below" },
      { id: "apply", label: "apply", positionPercent: 40, tone: "blue", labelPosition: "above" },
      { id: "verify", label: "verify ✓", positionPercent: 98, tone: "green", labelPosition: "below" },
    ],
    preview: {
      title: "Console preview at playhead",
      fullScreenLabel: "Open full screen ↗",
      serviceMapTitle: "Service map",
      services: [
        { id: "orders", name: "orders", pods: ["failed", "healthy"], status: { label: "degraded", tone: "red" } },
        { id: "web", name: "web", pods: ["healthy"], status: { label: "healthy", tone: "green" } },
        { id: "redis", name: "redis", pods: ["healthy"], status: { label: "healthy", tone: "green" } },
      ],
      auditTitle: "Audit events at 20:22:33.4",
      auditEvents: `{"actor":"agent","action":"proposed","proposal":"P52B45",\n "text":"set env CACHE_WARM_MB=16 on deploy/orders",\n "why":"memory went up after CACHE_WARM_MB changed 16 -> 256"}\n{"actor":"smoke-test","action":"approval_answer",\n "utterance":"haan apply kar do","verdict":"yes"}`,
      transcriptNotice: "Smoke runs have no voice track, so the transcript panel shows the approval utterance only.",
      proposedFix: {
        title: "Proposed fix · P52B45",
        command: "set env CACHE_WARM_MB=16 on deploy/orders",
        approval: { label: "“haan apply kar do” → yes", tone: "green" },
      },
    },
    workflow: {
      title: "Incident progress at playhead",
      steps: [
        { label: "Alert", value: "✓", state: "complete" },
        { label: "Call", value: "✓", state: "complete" },
        { label: "Investigate", value: "✓", state: "complete" },
        { label: "Propose", value: "✓", state: "complete" },
        { label: "Consent", value: "✓", state: "complete" },
        { label: "Apply", value: "6", state: "current" },
        { label: "Verify", value: "7", state: "upcoming" },
      ],
    },
  },
} satisfies ReplayConsolePresentationState;

export const s08LocalPresentationProvider: ConsolePresentationProvider<ReplayConsolePresentationState> =
  {
    getState: () => s08PresentationState,
  };
