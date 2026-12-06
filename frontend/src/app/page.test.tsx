import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import Home from "./page";

afterEach(cleanup);

test("renders the approved S05 applying and verification console", () => {
  render(<Home />);

  expect(screen.getByRole("heading", { name: "Service map" })).toBeTruthy();
  expect(screen.getByText("Rolling out")).toBeTruthy();
  expect(
    screen.getByText("new ReplicaSet 5d458986d4 · 2/2 Ready · old pod terminating"),
  ).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Voice call" })).toBeTruthy();
  expect(screen.getByText("Reporting check results as they arrive")).toBeTruthy();
  expect(screen.getByRole("button", { name: "Mute microphone" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Live transcript" })).toBeTruthy();
  expect(screen.getByText(/Fix apply ho gaya/)).toBeTruthy();

  expect(screen.getByRole("heading", { name: "Fix & verification" })).toBeTruthy();
  expect(
    screen.getByRole("status", { name: "Verification status: Verifying" }),
  ).toBeTruthy();
  expect(screen.getByText("Rollout complete")).toBeTruthy();
  expect(screen.getByText("SLO probe via svc/web")).toBeTruthy();

  expect(
    screen.getByRole("heading", {
      name: "SLO probe · GET /api/orders through svc/web",
    }),
  ).toBeTruthy();
  expect(screen.getByText("13/13 · 100%")).toBeTruthy();
  expect(screen.getByText("Verify")).toBeTruthy();
});
