import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { s02LocalPresentationProvider } from "@/lib/presentation/s02-local-provider";

import { IncomingCallOverlay } from "./incoming-call-overlay";

afterEach(cleanup);

const call = s02LocalPresentationProvider.getState().incomingCall;

test("matches the approved S02 call content and visual structure", () => {
  const { container } = render(<IncomingCallOverlay call={call} />);

  const dialog = screen.getByRole("alertdialog", {
    name: "OnCall SRE is calling…",
  });

  expect(dialog.getAttribute("aria-modal")).toBe("true");
  expect(container.querySelectorAll(".caller-pulse")).toHaveLength(3);
  expect(screen.getByText("P1 · INCOMING CALL · 20:22:31")).toBeTruthy();
  expect(
    screen.getByText("orders").closest(".incoming-call-summary")?.textContent,
  ).toBe("orders unavailable for 10 s · CrashLoopBackOff");
  expect(screen.getByText("1/2 pods ready")).toBeTruthy();
  expect(screen.getByText("restarts 1")).toBeTruthy();
  expect(
    screen.getByText("last change: “perf: warm cache 256 MiB for sale”"),
  ).toBeTruthy();
  expect(
    screen.getByText(
      /Accept opens the existing voice client in this tab\. Speak Hinglish or English\./,
    ),
  ).toBeTruthy();
  expect(
    screen.getByText(
      /Decline keeps the alert open; the agent will not act without you\./,
    ),
  ).toBeTruthy();
});

test("decline records a local intent while retaining the incoming-call alert", () => {
  const intents: Array<{ type: string; payload?: Record<string, unknown> }> = [];

  render(
    <IncomingCallOverlay
      call={call}
      onIntent={(intent) => {
        intents.push(intent);
      }}
    />,
  );

  fireEvent.click(screen.getByRole("button", { name: "Decline" }));

  expect(intents).toEqual([
    {
      type: "decline-call",
      payload: { affectedService: "orders" },
    },
  ]);
  expect(
    screen.getByRole("alertdialog", { name: "OnCall SRE is calling…" }).dataset
      .intentState,
  ).toBe("decline-call");
  expect(
    screen.getByRole("status").textContent,
  ).toBe(
    "Incoming call declined. Decline keeps the alert open; the agent will not act without you.",
  );
});

test("keeps decline and accept in the native keyboard tab order", () => {
  render(<IncomingCallOverlay call={call} />);

  const decline = screen.getByRole("button", { name: "Decline" });
  const accept = screen.getByRole("link", { name: "Accept" });

  expect(decline.getAttribute("tabindex")).toBeNull();
  expect(accept.getAttribute("tabindex")).toBeNull();
  expect(accept.getAttribute("href")).toBe("/client");

  decline.focus();
  expect(document.activeElement).toBe(decline);
  accept.focus();
  expect(document.activeElement).toBe(accept);
});
