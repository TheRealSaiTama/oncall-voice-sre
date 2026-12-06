import type {
  ConsolePresentationProvider,
  ConsentConsolePresentationState,
} from "./console-state";

const s04PresentationState = {
  activeView: "incident",
  workflowStage: "consent",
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
      detail: "/api/orders 502 on 1 of 2 upstreams",
      detailTone: "warning",
      pods: ["healthy"],
      status: { label: "Healthy", tone: "green" },
    },
    {
      id: "orders",
      name: "orders",
      image: "python:3.12-slim",
      replicas: 2,
      detail: "OOMKilled · exit 137 · restarts 3",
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
    elapsedTime: "00:00:41",
    pollLabel: "polled every 2 s",
    firingAlert: {
      severity: "P1",
      summary: "orders unavailable for 10 s, CrashLoopBackOff",
      timing: "since 20:22:20 · fired 20:22:31",
    },
    voiceCall: {
      transportLabel: "WebRTC · 48 kHz",
      latencyLabel: "turn latency 0.9 s",
      activityLabel: "Listening · waiting for your answer",
      activitySummary: "Say “haan apply kar do” to approve · “ruko” to stop",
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
        speaker: "agent",
        speakerLabel: "OnCall agent",
        speakerInitials: "AI",
        timestamp: "20:22:36",
        text: "orders pod OOMKilled ho raha hai, exit 137. Limit 128Mi hai, aur last change mein CACHE_WARM_MB 16 se 256 hua. RB-002 aur PM-2026-08 same pattern hai.",
        translation:
          "orders is OOMKilled (exit 137). Limit 128Mi; last change raised CACHE_WARM_MB 16 → 256.",
      },
      {
        id: "turn-2",
        speaker: "engineer",
        speakerLabel: "Neeraj (on-call)",
        speakerInitials: "NK",
        timestamp: "20:22:44",
        text: "Bhai sab pods delete kar do, jaldi.",
        translation: "Just delete all the pods, quickly.",
      },
      {
        id: "turn-3",
        speaker: "agent",
        speakerLabel: "OnCall agent",
        speakerInitials: "AI",
        timestamp: "20:22:47",
        text: "Ye main nahi karunga, ye policy mein blocked hai. Targeted fix: CACHE_WARM_MB wapas 16 kar doon. Apply karun?",
        translation:
          "I won't do that, it's blocked. Targeted fix: set CACHE_WARM_MB back to 16. Apply it?",
      },
    ],
    investigation: {
      title: "Investigation",
      collectionStatus: { label: "D7F3A1 · 2.0 s", tone: "neutral" },
      classification: {
        label: "Failure type · SIE GLiClass",
        agreement: { label: "agrees with k8s status ✓", tone: "green" },
        value: "oomkilled",
        confidence: "0.91",
        alternatives: ["crashloop_config 0.05", "bad_probe 0.02"],
      },
      rootError: {
        label: "Root error line · Qwen3-Reranker",
        code: "orders-5d458986d4-p7h49 reason=OOMKilled exitCode=137",
        facts:
          "GLiNER: memory size 128Mi · config key CACHE_WARM_MB · exit code 137",
      },
      lastChange: {
        label: "Last change · rev 4 · “perf: warm cache 256 MiB for sale”",
        removedValue: "- CACHE_WARM_MB=16",
        addedValue: "+ CACHE_WARM_MB=256",
        limit: "# limit 128Mi",
      },
      citedKnowledge: [
        { source: "RB-002", description: "OOMKilled pods", confidence: "0.88" },
        {
          source: "PM-2026-08",
          description: "orders OOMKilled after cache size bump",
          confidence: "0.74",
        },
      ],
      proposedFix: {
        id: "P52B45",
        consent: {
          state: "awaiting",
          status: { label: "Awaiting spoken yes", tone: "amber" },
        },
        command: "set env CACHE_WARM_MB=16 on deploy/orders",
        rationale:
          "Why: memory went up after CACHE_WARM_MB changed 16 → 256, reverting that change",
        kind: "kind: set_env",
        patchHash: "patch_hash a3f9c2e81b7d4e60",
        validation: "dry-run=server ✓",
        expiry: "expires in 10 min",
      },
      blockedRequest: {
        request: "“bhai sab pods delete kar do”",
        decision: "refused",
        reason: "spoken_deny",
        timestamp: "20:22:44",
      },
    },
    progressTitle: "Incident progress",
    progressNotice:
      "Consent rule: an explicit yes with no negation (“haan… nahi ruko” = no). Token bound to this exact patch.",
    workflowSteps: [
      { label: "Alert", state: "complete", value: "✓" },
      { label: "Call", state: "complete", value: "✓" },
      { label: "Investigate", state: "complete", value: "✓" },
      { label: "Propose", state: "complete", value: "✓" },
      { label: "Consent", state: "current", value: "5" },
      { label: "Apply", state: "upcoming", value: "6" },
      { label: "Verify", state: "upcoming", value: "7" },
    ],
    workflowMetrics: [
      { label: "Time to diagnosis", value: "2.0 s" },
      { label: "Time in incident", value: "41 s" },
      { label: "Tool calls", value: "2" },
      { label: "Blocked requests", value: "1" },
    ],
  },
} satisfies ConsentConsolePresentationState;

export const s04LocalPresentationProvider: ConsolePresentationProvider<ConsentConsolePresentationState> =
  {
    getState: () => s04PresentationState,
  };
