import type {
  ConsolePresentationProvider,
  InvestigationConsolePresentationState,
} from "./console-state";

const s03PresentationState = {
  activeView: "incident",
  workflowStage: "investigate",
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
      detail: "200 OK but /api/orders 502",
      detailTone: "warning",
      pods: ["healthy"],
      status: { label: "Healthy", tone: "green" },
    },
    {
      id: "orders",
      name: "orders",
      image: "python:3.12-slim",
      replicas: 2,
      detail: "orders-…-p7h49 CrashLoopBackOff · restarts 1",
      detailTone: "failure",
      pods: ["failed", "healthy"],
      status: { label: "Down", tone: "red" },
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
    elapsedTime: "00:00:13",
    pollLabel: "polled every 2 s",
    firingAlert: {
      severity: "P1",
      summary: "orders unavailable for 10 s, CrashLoopBackOff",
      timing: "since 20:22:20 · fired 20:22:31",
    },
    voiceCall: {
      transportLabel: "WebRTC · 48 kHz",
      latencyLabel: "turn latency 0.9 s",
      activityLabel: "Thinking · running a tool",
      activitySummary: "Reading pods, events, logs and the last rollout",
      muteLabel: "🎙 Mute",
      subtitlesLabel: "EN subtitles: on",
      hangUpLabel: "☏ Hang up",
      transcriptLabel: "Live transcript",
      transcriptContext: "Mic on · Hinglish (hi-IN) · Sarvam TTS",
      toolActivity: '◌ investigate(deployment="orders") · running 1.4 s',
    },
    transcript: [
      {
        id: "turn-1",
        speaker: "agent",
        speakerLabel: "OnCall agent",
        speakerInitials: "AI",
        timestamp: "20:22:32",
        text: "Namaste Neeraj. orders service down hai, 10 second se CrashLoopBackOff mein hai. Main check kar raha hoon, ek second.",
        translation: "orders is down, crash-looping for 10 s. Checking now.",
      },
      {
        id: "turn-2",
        speaker: "engineer",
        speakerLabel: "Neeraj (on-call)",
        speakerInitials: "NK",
        timestamp: "20:22:35",
        text: "Haan bolo, kya hua?",
        translation: "Yes, tell me, what happened?",
      },
    ],
    investigation: {
      title: "Investigation",
      collectionStatus: { label: "D7F3A1 · in progress", tone: "amber" },
      evidence: {
        collectionId: "D7F3A1",
        title: "Evidence collected",
        status: { label: "Evidence collected", tone: "green" },
        duration: "1.2 s",
        summaryTags: [
          "2 pods",
          "14 events",
          "40 log lines",
          "rollout history",
          "config drift vs last-good",
        ],
        summaryCode:
          "k8s reasons: OOMKilled, CrashLoopBackOff; exit codes: [137]\nmemory limit 128Mi; image python:3.12-slim",
        summaryHighlights: ["OOMKilled", "137"],
        observedSignals: [
          { label: "Pods", value: "2 inspected" },
          { label: "Events", value: "14 collected" },
          { label: "Logs", value: "40 lines collected" },
        ],
        signalCode:
          "orders-5d458986d4-p7h49 reason=OOMKilled\nexitCode=137 · CrashLoopBackOff",
        signalHighlights: ["OOMKilled", "137"],
        changeContext: [
          { label: "Rollout history", value: "rev 4" },
          { label: "Config drift", value: "CACHE_WARM_MB 16 → 256" },
          { label: "Memory limit", value: "128Mi" },
          { label: "Container image", value: "python:3.12-slim" },
        ],
        localOnlyNotice:
          "Evidence is presented from local reference state only. No cluster action is available from this drawer.",
        returnLabel: "Return to incident",
      },
      steps: [
        {
          id: "failure-type",
          label: "② Failure type · SIE GLiClass",
          state: "current",
          status: { label: "classifying…", tone: "amber" },
          skeletonWidths: ["wide", "medium", "short"],
        },
        {
          id: "root-error",
          label: "③ Root error line · Qwen3-Reranker",
          state: "pending",
          skeletonWidths: ["wide"],
        },
        {
          id: "key-values",
          label: "④ Key values · GLiNER",
          state: "pending",
          skeletonWidths: ["medium"],
        },
        {
          id: "runbook",
          label: "⑤ Runbook & postmortem · bge-m3 + rerank",
          state: "pending",
          skeletonWidths: ["large"],
        },
        {
          id: "proposal",
          label: "⑥ Proposed fix",
          state: "pending",
          skeletonWidths: ["short"],
        },
      ],
    },
    progressTitle: "Incident progress",
    progressNotice:
      "Writes are locked until you say yes · every step lands in runs/audit.jsonl",
    workflowSteps: [
      { label: "Alert", state: "complete", value: "✓" },
      { label: "Call", state: "complete", value: "✓" },
      { label: "Investigate", state: "current", value: "3" },
      { label: "Propose", state: "upcoming", value: "4" },
      { label: "Consent", state: "upcoming", value: "5" },
      { label: "Apply", state: "upcoming", value: "6" },
      { label: "Verify", state: "upcoming", value: "7" },
    ],
    workflowMetrics: [
      { label: "Alert → call", value: "1.1 s" },
      { label: "Time in incident", value: "13 s" },
      { label: "Tool calls", value: "1" },
      { label: "Blocked requests", value: "0" },
    ],
  },
} satisfies InvestigationConsolePresentationState;

export const s03LocalPresentationProvider: ConsolePresentationProvider<InvestigationConsolePresentationState> =
  {
    getState: () => s03PresentationState,
  };
