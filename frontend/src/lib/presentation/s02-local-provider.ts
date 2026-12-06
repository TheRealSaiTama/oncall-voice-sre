import type {
  ConsolePresentationProvider,
  IncomingCallConsolePresentationState,
} from "./console-state";
import { s01LocalPresentationProvider } from "./s01-local-provider";

const standbyState = s01LocalPresentationProvider.getState();

const s02PresentationState = {
  ...standbyState,
  workflowStage: "incoming-call",
  standby: {
    ...standbyState.standby,
    incidentStatus: "00:00:11",
  },
  services: standbyState.services.map((service) =>
    service.id === "orders"
      ? {
          ...service,
          detail: "CrashLoopBackOff · 1 restart",
          status: { label: "Down", tone: "red" },
        }
      : service,
  ),
  incomingCall: {
    badgeLabel: "P1 · INCOMING CALL · 20:22:31",
    callerInitials: "OC",
    headline: "OnCall SRE is calling…",
    affectedService: "orders",
    alertSummary: "unavailable for 10 s · CrashLoopBackOff",
    readinessLabel: "1/2 pods ready",
    restartLabel: "restarts 1",
    lastChangeLabel: "last change: “perf: warm cache 256 MiB for sale”",
    declineLabel: "Decline",
    acceptLabel: "Accept",
    acceptHref: "/client",
    guidance:
      "Accept opens the existing voice client in this tab. Speak Hinglish or English.",
    declineExplanation:
      "Decline keeps the alert open; the agent will not act without you.",
  },
} satisfies IncomingCallConsolePresentationState;

export const s02LocalPresentationProvider: ConsolePresentationProvider<IncomingCallConsolePresentationState> =
  {
    getState: () => s02PresentationState,
  };
