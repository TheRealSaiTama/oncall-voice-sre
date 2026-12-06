import type {
  ConsolePresentationProvider,
  VerificationConsolePresentationState,
} from "./console-state";

const s05PresentationState = {
  activeView: "incident",
  workflowStage: "verify",
  brandName: "OnCall Voice SRE",
  avatarLabel: "Neeraj Kumar",
  avatarInitials: "NK",
  navigation: [
    { label: "Console", href: "#incident-console", isActive: true },
    { label: "Incidents", href: "#incidents", isActive: false },
    { label: "Replays", href: "#replays", isActive: false },
    { label: "Policy", href: "#policy", isActive: false },
  ],
  environment: "kind-oncall · ns/shop",
  consoleStatuses: [
    { label: "SIE · 9/9 models", tone: "green" },
    { label: "Voice ready", tone: "green" },
    { label: "LIVE", tone: "blue" },
  ],
  services: [
    {
      id: "web",
      name: "web",
      image: "nginx:1.27-alpine",
      replicas: 1,
      detail: "/api/orders 200 OK",
      detailTone: "muted",
      pods: ["healthy"],
      status: { label: "Healthy", tone: "green" },
    },
    {
      id: "orders",
      name: "orders",
      image: "python:3.12-slim · rev 5",
      replicas: 3,
      detail: "new ReplicaSet 5d458986d4 · 2/2 Ready · old pod terminating",
      detailTone: "warning",
      pods: ["healthy", "healthy", "terminating"],
      status: { label: "Rolling out", tone: "amber" },
    },
    {
      id: "redis",
      name: "redis",
      image: "redis:7-alpine",
      replicas: 1,
      detail: "PING +PONG",
      detailTone: "muted",
      pods: ["healthy"],
      status: { label: "Healthy", tone: "green" },
    },
  ],
  incident: {
    id: "INC-1205-2222",
    elapsedTime: "00:01:02",
    pollLabel: "polled every 2 s",
    voiceCall: {
      transportLabel: "WebRTC · 48 kHz",
      latencyLabel: "turn latency 0.9 s",
      activityLabel: "Speaking",
      activitySummary: "Reporting check results as they arrive",
      muteLabel: "🎙 Mute",
      subtitlesLabel: "EN subtitles: on",
      hangUpLabel: "☏ Hang up",
      transcriptLabel: "Live transcript",
      transcriptContext: "Mic on · Hinglish (hi-IN) · Sarvam TTS",
      toolActivity: "",
    },
    transcript: [
      {
        id: "turn-1",
        speaker: "engineer",
        speakerLabel: "Neeraj (on-call)",
        speakerInitials: "NK",
        timestamp: "20:22:51",
        text: "Haan apply kar do.",
        translation: "Yes, apply it.",
      },
      {
        id: "turn-2",
        speaker: "agent",
        speakerLabel: "OnCall agent",
        speakerInitials: "AI",
        timestamp: "20:23:12",
        text: "Fix apply ho gaya. Rollout aur pods check ho gaye, ab 20 requests ka SLO probe chal raha hai.",
        translation:
          "Fix applied. Rollout and pods are fine; running the 20-request SLO probe now.",
      },
    ],
    progressTitle: "SLO probe · GET /api/orders through svc/web",
    progressNotice: "needs ≥ 95% 200 OK and p95 ≤ 500 ms",
    workflowSteps: [
      { label: "Alert", state: "complete", value: "✓" },
      { label: "Call", state: "complete", value: "✓" },
      { label: "Investigate", state: "complete", value: "✓" },
      { label: "Propose", state: "complete", value: "✓" },
      { label: "Consent", state: "complete", value: "✓" },
      { label: "Apply", state: "complete", value: "✓" },
      { label: "Verify", state: "current", value: "7" },
    ],
    workflowMetrics: [],
    verification: {
      title: "Fix & verification",
      status: { label: "Verifying", tone: "amber" },
      consentId: "P52B45",
      consentStatus: { label: "Approved by voice", tone: "green" },
      consentVerdict: "haan apply kar do → verdict yes",
      consentActor: "who: on-call",
      consentTimestamp: "20:22:51",
      patchHash: "token → patch_hash a3f9c2e81b7d4e60",
      appliedChange: [
        "$ kubectl -n shop set env deploy/orders CACHE_WARM_MB=16 --dry-run=server  ok",
        "$ kubectl -n shop set env deploy/orders CACHE_WARM_MB=16",
        "deployment.apps/orders env updated",
      ],
      healthChecks: [
        { label: "Rollout complete", status: "complete", value: "6.1 s" },
        { label: "Every pod Ready", status: "complete", value: "2 / 2" },
        { label: "Restarts flat for 20 s", status: "complete", value: "0 → 0" },
        {
          label: "SLO probe via svc/web",
          status: "running",
          value: "13 / 20 requests",
        },
      ],
      recoveryNotice:
        "“Fixed” means all four pass. The model saying it is fixed does not count.",
      podRestartWindow: {
        title: "Pod restarts · 20 s window",
        status: "complete",
        progressPercent: 100,
        podResults: [
          { podName: "orders-5d458986d4-dzv84", result: "0 → 0" },
          { podName: "orders-5d458986d4-p7h49", result: "0 → 0" },
        ],
        completionLabel: "Window complete · flat ✓",
      },
      sloProbe: {
        title: "SLO probe · GET /api/orders through svc/web",
        threshold: "needs ≥ 95% 200 OK and p95 ≤ 500 ms",
        completedRequests: 13,
        totalRequests: 20,
        metrics: [
          { label: "Success so far", value: "13/13 · 100%", tone: "green" },
          {
            label: "p95 latency",
            value: "15.6 ms / 500",
            tone: "green",
            progressPercent: 4,
          },
        ],
      },
    },
  },
} satisfies VerificationConsolePresentationState;

export const s05LocalPresentationProvider: ConsolePresentationProvider<VerificationConsolePresentationState> =
  {
    getState: () => s05PresentationState,
  };
