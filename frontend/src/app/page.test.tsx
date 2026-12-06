import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import Home from "./page";

afterEach(cleanup);

test("renders the approved S07 uncertain-diagnosis console", () => {
  render(<Home />);

  expect(screen.getByRole("heading", { name: "Service map" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Voice call" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Investigation" })).toBeTruthy();
  expect(screen.getByText("No fix proposed")).toBeTruthy();
  expect(screen.getByText("Suggested read-only checks")).toBeTruthy();
  expect(screen.getByText("Paused at Investigate · abstain rule fired")).toBeTruthy();
});
