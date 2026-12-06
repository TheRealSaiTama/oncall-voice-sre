import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import Home from "./page";

afterEach(cleanup);

test("renders the approved S08 replay console entry point", () => {
  render(<Home />);

  expect(screen.getByRole("heading", { name: "Recorded runs" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: /oomkilled · 5 Dec 2026 20:22:20/ })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Console preview at playhead" })).toBeTruthy();
  expect(screen.getByText("REPLAY · not live")).toBeTruthy();
});
