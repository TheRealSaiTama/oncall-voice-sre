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
  | "red";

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

export interface IncomingCallConsolePresentationState extends ConsolePresentationState {
  activeView: "incident";
  workflowStage: "incoming-call";
  standby: StandbyPresentation;
  incomingCall: IncomingCallPresentation;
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

export type ConsoleIntentType =
  | "navigate"
  | "open-evidence"
  | "close-evidence"
  | "review-proposal"
  | "select-replay"
  | "play-replay"
  | "pause-replay"
  | "seek-replay"
  | "toggle-mute"
  | "end-call"
  | "decline-call"
  | "open-voice-client";

export interface ConsoleIntent {
  type: ConsoleIntentType;
  payload?: Readonly<Record<string, unknown>>;
}

export interface ConsolePresentationProvider<
  TState extends ConsolePresentationState,
> {
  getState(): TState;
}
