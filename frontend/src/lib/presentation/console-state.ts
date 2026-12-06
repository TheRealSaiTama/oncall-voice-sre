export type WorkflowStage =
  | "standby"
  | "incoming-call"
  | "investigate"
  | "propose"
  | "consent"
  | "apply"
  | "verify"
  | "recovered"
  | "abstained"
  | "replay";

export type ConsoleView = "incident" | "replay";
export type PresentationStatusTone =
  | "neutral"
  | "green"
  | "blue"
  | "amber"
  | "red"
  | "violet";

export interface StatusPresentation {
  label: string;
  tone: PresentationStatusTone;
}

export interface ServicePresentation {
  id: string;
  name: string;
  image: string;
  replicas: number;
  detail: string;
  status: StatusPresentation;
}

export interface NavigationItemPresentation {
  label: string;
  href: string;
  isActive: boolean;
}

export interface RecentIncidentPresentation {
  id: string;
  fault: string;
  detectionTime: string;
  outcome: StatusPresentation;
  checksSummary: string;
  replayLabel: string;
}

export interface ReadinessModelPresentation {
  label: string;
  model: string;
  status: StatusPresentation;
}

export interface ReadinessNotePresentation {
  prefix: string;
  command: string;
  suffix: string;
}

export interface SystemReadinessPresentation {
  title: string;
  checks: readonly StatusPresentation[];
  models: readonly ReadinessModelPresentation[];
  note: ReadinessNotePresentation;
}

export interface ChaosScenarioPresentation {
  id: string;
  name: string;
  service: string;
  description: string;
  expectedOutcome: string;
}

export interface StandbyPresentation {
  brandName: string;
  avatarLabel: string;
  avatarInitials: string;
  navigation: readonly NavigationItemPresentation[];
  environment: string;
  consoleStatuses: readonly StatusPresentation[];
  incidentStatus: string;
  serviceMapTitle: string;
  serviceLevelSummary: StatusPresentation;
  updatedLabel: string;
  recentIncidentsTitle: string;
  recentIncidentsSource: string;
  recentIncidents: readonly RecentIncidentPresentation[];
  smokeSuiteLabel: string;
  smokeSuiteResult: string;
  evaluationStatus: StatusPresentation;
  readiness: SystemReadinessPresentation;
  chaosLabTitle: string;
  chaosLabStatus: StatusPresentation;
  resetLabel: string;
  chaosScenarios: readonly ChaosScenarioPresentation[];
  injectLabel: string;
  detailsLabel: string;
  demoGuidanceTitle: string;
  demoGuidancePrefix: string;
  demoGuidanceActor: string;
  demoGuidanceSuffix: string;
  startTestCallLabel: string;
  startTestCallHint: string;
}

export interface IncomingCallPresentation {
  badgeLabel: string;
  callerInitials: string;
  headline: string;
  affectedService: string;
  alertSummary: string;
  readinessLabel: string;
  restartLabel: string;
  lastChangeLabel: string;
  declineLabel: string;
  acceptLabel: string;
  acceptHref: "/client";
  guidance: string;
  declineExplanation: string;
}

export type InvestigationPodState = "healthy" | "failed" | "terminating";
export type InvestigationServiceDetailTone = "warning" | "failure" | "muted";

export interface InvestigationServicePresentation extends ServicePresentation {
  detailTone: InvestigationServiceDetailTone;
  pods: readonly InvestigationPodState[];
}

export interface FiringAlertPresentation {
  severity: string;
  summary: string;
  timing: string;
}

export interface VoiceCallPresentation {
  transportLabel: string;
  latencyLabel: string;
  activityLabel: string;
  activitySummary: string;
  muteLabel: string;
  subtitlesLabel: string;
  hangUpLabel: string;
  transcriptLabel: string;
  transcriptContext: string;
  toolActivity: string;
}

export type TranscriptSpeaker = "agent" | "engineer";

export interface TranscriptTurnPresentation {
  id: string;
  speaker: TranscriptSpeaker;
  speakerLabel: string;
  speakerInitials: string;
  timestamp: string;
  text: string;
  translation?: string;
}

export interface EvidenceCountPresentation {
  label: string;
  value: string;
}

export interface EvidenceFactPresentation {
  label: string;
  value: string;
}

export interface EvidenceContextPresentation {
  label: string;
  value: string;
}

export interface EvidencePresentation {
  collectionId: string;
  title: string;
  status: StatusPresentation;
  duration: string;
  summaryTags: readonly string[];
  summaryCode: string;
  summaryHighlights: readonly string[];
  observedSignals: readonly EvidenceCountPresentation[];
  signalCode: string;
  signalHighlights: readonly string[];
  changeContext: readonly EvidenceContextPresentation[];
  localOnlyNotice: string;
  returnLabel: string;
}

export type InvestigationStepState = "complete" | "current" | "pending";

export interface InvestigationStepPresentation {
  id: string;
  label: string;
  state: InvestigationStepState;
  duration?: string;
  status?: StatusPresentation;
  skeletonWidths?: readonly ("wide" | "medium" | "large" | "short")[];
}

export type WorkflowStepState = "complete" | "current" | "upcoming";

export interface WorkflowStepPresentation {
  label: string;
  state: WorkflowStepState;
  value: string;
}

export interface WorkflowMetricPresentation {
  label: string;
  value: string;
}

export interface InvestigationPresentation {
  title: string;
  collectionStatus: StatusPresentation;
  evidence: EvidencePresentation;
  steps: readonly InvestigationStepPresentation[];
}

export interface ActiveIncidentPresentation {
  id: string;
  elapsedTime: string;
  pollLabel: string;
  firingAlert: FiringAlertPresentation;
  voiceCall: VoiceCallPresentation;
  transcript: readonly TranscriptTurnPresentation[];
  investigation: InvestigationPresentation;
  progressTitle: string;
  progressNotice: string;
  workflowSteps: readonly WorkflowStepPresentation[];
  workflowMetrics: readonly WorkflowMetricPresentation[];
}

export interface AbstentionScorePresentation {
  label: string;
  score: number;
  tone: "amber" | "neutral";
}

export interface ReadOnlyCheckPresentation {
  id: string;
  label: string;
}

export interface AbstentionPresentation {
  /** An abstained diagnosis must never carry a patch proposal or proposal action. */
  proposedFix?: never;
  proposalAction?: never;
  title: string;
  collectionStatus: StatusPresentation;
  cardLabel: string;
  noFixStatus: StatusPresentation;
  headline: string;
  scores: readonly AbstentionScorePresentation[];
  policyRules: readonly {
    label: string;
    value: string;
    result: "fail" | "agrees";
  }[];
  writesLockedTitle: string;
  writesLockedDetail: string;
  readOnlyChecksTitle: string;
  readOnlyChecks: readonly ReadOnlyCheckPresentation[];
  readOnlyChecksNotice: string;
  evidenceTitle: string;
  evidenceLines: readonly string[];
}

export interface AbstentionActiveIncidentPresentation extends Omit<
  ActiveIncidentPresentation,
  "investigation"
> {
  investigation: AbstentionPresentation;
}

export interface AbstentionConsolePresentationState extends ConsolePresentationState {
  activeView: "incident";
  workflowStage: "abstained";
  services: readonly InvestigationServicePresentation[];
  navigation: readonly NavigationItemPresentation[];
  brandName: string;
  avatarLabel: string;
  avatarInitials: string;
  environment: string;
  consoleStatuses: readonly StatusPresentation[];
  incident: AbstentionActiveIncidentPresentation;
}

export interface ConsentClassificationPresentation {
  label: string;
  agreement: StatusPresentation;
  value: string;
  confidence: string;
  alternatives: readonly string[];
}

export interface ConsentRootErrorPresentation {
  label: string;
  code: string;
  facts: string;
}

export interface ConsentLastChangePresentation {
  label: string;
  removedValue: string;
  addedValue: string;
  limit: string;
}

export interface ConsentKnowledgePresentation {
  source: string;
  description: string;
  confidence: string;
}

export type ConsentDecisionState = "awaiting" | "approved" | "refused";

export interface ConsentDecisionPresentation {
  state: ConsentDecisionState;
  status: StatusPresentation;
}

export interface ProposedFixPresentation {
  id: string;
  consent: ConsentDecisionPresentation;
  command: string;
  rationale: string;
  kind: string;
  patchHash: string;
  validation: string;
  expiry: string;
}

export interface BlockedRequestPresentation {
  request: string;
  decision: string;
  reason: string;
  timestamp: string;
}

export interface ConsentInvestigationPresentation {
  title: string;
  collectionStatus: StatusPresentation;
  classification: ConsentClassificationPresentation;
  rootError: ConsentRootErrorPresentation;
  lastChange: ConsentLastChangePresentation;
  citedKnowledge: readonly ConsentKnowledgePresentation[];
  proposedFix: ProposedFixPresentation;
  blockedRequest: BlockedRequestPresentation;
}

export interface ConsentActiveIncidentPresentation extends Omit<
  ActiveIncidentPresentation,
  "investigation"
> {
  investigation: ConsentInvestigationPresentation;
}

export interface IncomingCallConsolePresentationState extends ConsolePresentationState {
  activeView: "incident";
  workflowStage: "incoming-call";
  standby: StandbyPresentation;
  incomingCall: IncomingCallPresentation;
}

export interface InvestigationConsolePresentationState extends ConsolePresentationState {
  activeView: "incident";
  workflowStage: "investigate";
  services: readonly InvestigationServicePresentation[];
  navigation: readonly NavigationItemPresentation[];
  brandName: string;
  avatarLabel: string;
  avatarInitials: string;
  environment: string;
  consoleStatuses: readonly StatusPresentation[];
  incident: ActiveIncidentPresentation;
}

export interface ConsentConsolePresentationState extends ConsolePresentationState {
  activeView: "incident";
  workflowStage: "consent";
  services: readonly InvestigationServicePresentation[];
  navigation: readonly NavigationItemPresentation[];
  brandName: string;
  avatarLabel: string;
  avatarInitials: string;
  environment: string;
  consoleStatuses: readonly StatusPresentation[];
  incident: ConsentActiveIncidentPresentation;
}

export type VerificationProgressState = "complete" | "running";

export interface VerificationCheckPresentation {
  label: string;
  status: VerificationProgressState;
  value: string;
}

export interface RecoveryMetricPresentation {
  label: string;
  value: string;
  tone: PresentationStatusTone;
  progressPercent?: number;
}

export interface VerificationPresentation {
  title: string;
  status: StatusPresentation;
  consentId: string;
  consentStatus: StatusPresentation;
  consentVerdict: string;
  consentActor: string;
  consentTimestamp: string;
  patchHash: string;
  appliedChange: readonly string[];
  healthChecks: readonly VerificationCheckPresentation[];
  recoveryNotice: string;
  podRestartWindow: {
    title: string;
    status: VerificationProgressState;
    progressPercent: number;
    podResults: readonly { podName: string; result: string }[];
    completionLabel: string;
  };
  sloProbe: {
    title: string;
    threshold: string;
    completedRequests: number;
    totalRequests: number;
    metrics: readonly RecoveryMetricPresentation[];
  };
}

export interface VerificationActiveIncidentPresentation extends Omit<
  ActiveIncidentPresentation,
  "firingAlert" | "investigation"
> {
  verification: VerificationPresentation;
}

export interface VerificationConsolePresentationState extends ConsolePresentationState {
  activeView: "incident";
  workflowStage: "verify";
  services: readonly InvestigationServicePresentation[];
  navigation: readonly NavigationItemPresentation[];
  brandName: string;
  avatarLabel: string;
  avatarInitials: string;
  environment: string;
  consoleStatuses: readonly StatusPresentation[];
  incident: VerificationActiveIncidentPresentation;
}

export interface ReportMetricPresentation {
  label: string;
  value: string;
  detail: string;
  tone: PresentationStatusTone;
}

export interface ReportTimelineEventPresentation {
  id: string;
  timestamp: string;
  event: string;
  actor: string;
  detail: string;
  tone: "green" | "blue" | "amber" | "red";
}

export interface IncidentReportPresentation {
  status: StatusPresentation;
  resolvedDuration: string;
  date: string;
  headline: string;
  actions: {
    postmortemLabel: string;
    auditLabel: string;
    replayLabel: string;
  };
  metrics: readonly ReportMetricPresentation[];
  timelineTitle: string;
  timelineControls: readonly string[];
  timeline: readonly ReportTimelineEventPresentation[];
  summary: string;
  summarySource: string;
  rootCauseTitle: string;
  removedSetting: string;
  removedDetail: string;
  appliedSetting: string;
  appliedDetail: string;
  references: readonly string[];
  followUps: readonly string[];
}

export interface ReportConsolePresentationState extends ConsolePresentationState {
  activeView: "incident";
  workflowStage: "recovered";
  navigation: readonly NavigationItemPresentation[];
  brandName: string;
  avatarLabel: string;
  avatarInitials: string;
  environment: string;
  consoleStatuses: readonly StatusPresentation[];
  incidentId: string;
  report: IncidentReportPresentation;
}

export interface ReplayRunPresentation {
  id: string;
  label: string;
  outcome: StatusPresentation;
  dateLabel: string;
  durationLabel: string;
  isSelected: boolean;
}

export type ReplayTimelineMarkerTone =
  | "amber"
  | "red"
  | "orange"
  | "blue"
  | "green";
export type ReplayTimelineMarkerLabelPosition = "above" | "below";

export interface ReplayTimelineMarkerPresentation {
  id: string;
  label: string;
  positionPercent: number;
  tone: ReplayTimelineMarkerTone;
  labelPosition: ReplayTimelineMarkerLabelPosition;
}

export type ReplayPlaybackSpeed = 0.5 | 1 | 2;

export interface ReplaySpeedControlPresentation {
  label: string;
  speed: ReplayPlaybackSpeed;
  isSelected: boolean;
}

export interface ReplayPreviewServicePresentation {
  id: string;
  name: string;
  pods: readonly InvestigationPodState[];
  status: StatusPresentation;
}

export interface ReplayPreviewPresentation {
  title: string;
  fullScreenLabel: string;
  serviceMapTitle: string;
  services: readonly ReplayPreviewServicePresentation[];
  auditTitle: string;
  auditEvents: string;
  transcriptNotice: string;
  proposedFix: {
    title: string;
    command: string;
    approval: StatusPresentation;
  };
}

export interface ReplayWorkflowPresentation {
  title: string;
  steps: readonly WorkflowStepPresentation[];
}

export interface ReplayPresentation {
  /** Recorded state only. It never represents a live incident or mutation capability. */
  statusLabel: string;
  clockLabel: string;
  recordedRunsTitle: string;
  runs: readonly ReplayRunPresentation[];
  runsSourcePrefix: string;
  runsAuditSource: string;
  runsSourceJoiner: string;
  runsCallSource: string;
  runsSourceSuffix: string;
  title: string;
  description: string;
  speedControls: readonly ReplaySpeedControlPresentation[];
  jumpLabel: string;
  previousLabel: string;
  playLabel: string;
  pauseLabel: string;
  nextLabel: string;
  isPlaying: boolean;
  progressPercent: number;
  readOnlyNotice: string;
  timelineMarkers: readonly ReplayTimelineMarkerPresentation[];
  preview: ReplayPreviewPresentation;
  workflow: ReplayWorkflowPresentation;
}

export interface ReplayConsolePresentationState extends ConsolePresentationState {
  activeView: "replay";
  workflowStage: "replay";
  navigation: readonly NavigationItemPresentation[];
  brandName: string;
  avatarLabel: string;
  avatarInitials: string;
  environment: string;
  consoleStatuses: readonly StatusPresentation[];
  replay: ReplayPresentation;
}

export interface ConsolePresentationState {
  activeView: ConsoleView;
  workflowStage: WorkflowStage;
  services: readonly ServicePresentation[];
}

export interface StandbyConsolePresentationState extends ConsolePresentationState {
  activeView: "incident";
  workflowStage: "standby";
  standby: StandbyPresentation;
}

export interface NavigateIntent {
  type: "navigate";
  payload: { href: string };
}

export interface EvidenceIntent {
  type: "open-evidence" | "close-evidence";
  payload: { collectionId: string };
}

export interface ToggleMuteIntent {
  type: "toggle-mute";
  payload: { incidentId: string };
}

export interface EndCallIntent {
  type: "end-call";
  payload: { incidentId: string };
}

export interface DeclineCallIntent {
  type: "decline-call";
  payload: { affectedService: string };
}

export interface OpenVoiceClientIntent {
  type: "open-voice-client";
  payload: { href: "/client" };
}

export interface ReviewProposalIntent {
  type: "review-proposal";
  payload?: Readonly<Record<string, unknown>>;
}

/** Opens a recorded run and never targets a live incident. */
export interface SelectReplayRunIntent {
  type: "select-replay";
  payload: { replayId: string };
}

/** Opens the replay view for a report's incident without replaying it yet. */
export interface SelectIncidentReplayIntent {
  type: "select-replay";
  payload: { incidentId: string };
}

export interface SetReplaySpeedIntent {
  type: "set-replay-speed";
  payload: { replayId: string; speed: ReplayPlaybackSpeed };
}

export interface PlayReplayIntent {
  type: "play-replay";
  payload: { replayId: string; speed: ReplayPlaybackSpeed };
}

export interface PauseReplayIntent {
  type: "pause-replay";
  payload: { replayId: string };
}

export type ReplaySeekDestination = "previous-event" | "next-event" | "verify";

export interface SeekReplayIntent {
  type: "seek-replay";
  payload: {
    replayId: string;
    destination: ReplaySeekDestination;
    positionPercent: number;
  };
}

export interface ViewPostmortemIntent {
  type: "view-postmortem";
  payload: { incidentId: string };
}

export interface ViewAuditIntent {
  type: "view-audit";
  payload: { incidentId: string };
}

export type ReportConsoleIntent =
  | ViewPostmortemIntent
  | ViewAuditIntent
  | SelectIncidentReplayIntent;

export interface RefuseProposalIntent {
  type: "refuse-proposal";
  payload: { incidentId: string; proposalId: string; patchHash: string };
}

export interface ApproveProposalIntent {
  type: "approve-proposal";
  payload: { incidentId: string; proposalId: string; patchHash: string };
}

export type InvestigationConsoleIntent =
  | NavigateIntent
  | EvidenceIntent
  | ToggleMuteIntent
  | EndCallIntent;

export type ConsentConsoleIntent =
  | InvestigationConsoleIntent
  | ApproveProposalIntent
  | RefuseProposalIntent;

export type VerificationConsoleIntent = InvestigationConsoleIntent;

export interface RunReadOnlyCheckIntent {
  type: "run-read-only-check";
  payload: { incidentId: string; checkId: string };
}

export type AbstentionConsoleIntent =
  | InvestigationConsoleIntent
  | RunReadOnlyCheckIntent;

/**
 * Recorded-playback controls only. This union deliberately excludes proposal,
 * incident, service, and network operations so replay UI cannot address live state.
 */
export type ReplayConsoleIntent =
  | SelectReplayRunIntent
  | SetReplaySpeedIntent
  | PlayReplayIntent
  | PauseReplayIntent
  | SeekReplayIntent;

export type ConsoleIntent =
  | AbstentionConsoleIntent
  | ConsentConsoleIntent
  | VerificationConsoleIntent
  | DeclineCallIntent
  | OpenVoiceClientIntent
  | ReviewProposalIntent
  | ReportConsoleIntent
  | ReplayConsoleIntent;

export interface ConsolePresentationProvider<
  TState extends ConsolePresentationState,
> {
  getState(): TState;
}
