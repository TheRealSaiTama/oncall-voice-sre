"use client";

import { useEffect, useRef, useState } from "react";

import type { ConsoleIntent } from "@/lib/presentation/console-state";

import { StatusChip } from "./console-primitives";

type EvidenceDrawerProps = {
  onIntent?: (intent: ConsoleIntent) => void;
};

const focusableSelector = [
  "button:not([disabled])",
  "[href]",
  "input:not([disabled])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  '[tabindex]:not([tabindex="-1"])',
].join(",");

export function EvidenceDrawer({ onIntent }: EvidenceDrawerProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [returnNotice, setReturnNotice] = useState("");
  const triggerRef = useRef<HTMLButtonElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!isOpen) {
      return;
    }

    const frame = window.requestAnimationFrame(() => {
      closeButtonRef.current?.focus();
    });

    return () => window.cancelAnimationFrame(frame);
  }, [isOpen]);

  function recordIntent(type: "open-evidence" | "close-evidence") {
    onIntent?.({
      type,
      payload: { collectionId: "D7F3A1" },
    });
  }

  function openDrawer() {
    setReturnNotice("");
    setIsOpen(true);
    recordIntent("open-evidence");
  }

  function closeDrawer() {
    setIsOpen(false);
    setReturnNotice("Evidence drawer closed. Returned to incident.");
    recordIntent("close-evidence");
    triggerRef.current?.focus();
  }

  function handleDialogKeyDown(event: React.KeyboardEvent<HTMLElement>) {
    if (event.key === "Escape") {
      event.preventDefault();
      closeDrawer();
      return;
    }

    if (event.key !== "Tab") {
      return;
    }

    const focusableElements = Array.from(
      dialogRef.current?.querySelectorAll<HTMLElement>(focusableSelector) ?? [],
    );
    const firstFocusable = focusableElements[0];
    const lastFocusable = focusableElements.at(-1);

    if (!firstFocusable || !lastFocusable) {
      return;
    }

    if (event.shiftKey && document.activeElement === firstFocusable) {
      event.preventDefault();
      lastFocusable.focus();
    } else if (!event.shiftKey && document.activeElement === lastFocusable) {
      event.preventDefault();
      firstFocusable.focus();
    }
  }

  return (
    <>
      <article className="investigation-card investigation-card--complete evidence-drawer__trigger">
        <button
          aria-describedby="evidence-trigger-description"
          aria-haspopup="dialog"
          aria-label="Open evidence drawer"
          className="evidence-drawer__open"
          onClick={openDrawer}
          ref={triggerRef}
          type="button"
        >
          <span className="sr-only">Open evidence drawer</span>
        </button>
        <div className="investigation-card__heading">
          <h3>① Evidence collected</h3>
          <span className="mono">1.2 s</span>
        </div>
        <div className="investigation-evidence-tags" aria-label="Evidence summary">
          <StatusChip><span className="mono">2 pods</span></StatusChip>
          <StatusChip><span className="mono">14 events</span></StatusChip>
          <StatusChip><span className="mono">40 log lines</span></StatusChip>
          <StatusChip><span className="mono">rollout history</span></StatusChip>
          <StatusChip><span className="mono">config drift vs last-good</span></StatusChip>
        </div>
        <pre className="investigation-code">k8s reasons: <mark>OOMKilled</mark>, CrashLoopBackOff; exit codes: [<mark>137</mark>]{"\n"}memory limit 128Mi; image python:3.12-slim</pre>
        <span className="sr-only" id="evidence-trigger-description">
          Open the evidence drawer for collection D7F3A1.
        </span>
      </article>

      <p aria-live="polite" className="sr-only" role="status">
        {returnNotice}
      </p>

      {isOpen && (
        <div className="evidence-drawer__overlay" onMouseDown={(event) => {
          if (event.target === event.currentTarget) {
            closeDrawer();
          }
        }}>
          <aside
            aria-describedby="evidence-drawer-description"
            aria-labelledby="evidence-drawer-title"
            aria-modal="true"
            className="evidence-drawer"
            onKeyDown={handleDialogKeyDown}
            ref={dialogRef}
            role="dialog"
          >
            <header className="evidence-drawer__header">
              <div>
                <p className="evidence-drawer__eyebrow">Investigation evidence</p>
                <h2 id="evidence-drawer-title">Evidence details</h2>
              </div>
              <button
                aria-label="Close evidence drawer"
                className="evidence-drawer__close"
                onClick={closeDrawer}
                ref={closeButtonRef}
                type="button"
              >
                <span aria-hidden="true">×</span>
              </button>
            </header>

            <div className="evidence-drawer__body" id="evidence-drawer-description">
              <div className="evidence-drawer__summary">
                <StatusChip tone="green">Evidence collected</StatusChip>
                <span className="mono">D7F3A1 · 1.2 s</span>
              </div>

              <section aria-labelledby="evidence-signals-title" className="evidence-drawer__section">
                <h3 id="evidence-signals-title">Observed signals</h3>
                <dl className="evidence-drawer__facts">
                  <div>
                    <dt>Pods</dt>
                    <dd><span className="mono">2</span> inspected</dd>
                  </div>
                  <div>
                    <dt>Events</dt>
                    <dd><span className="mono">14</span> collected</dd>
                  </div>
                  <div>
                    <dt>Logs</dt>
                    <dd><span className="mono">40</span> lines collected</dd>
                  </div>
                </dl>
                <pre className="investigation-code">orders-5d458986d4-p7h49 reason=<mark>OOMKilled</mark>{"\n"}exitCode=<mark>137</mark> · CrashLoopBackOff</pre>
              </section>

              <section aria-labelledby="evidence-context-title" className="evidence-drawer__section">
                <h3 id="evidence-context-title">Change context</h3>
                <ul className="evidence-drawer__list">
                  <li><span>Rollout history</span><strong className="mono">rev 4</strong></li>
                  <li><span>Config drift</span><strong className="mono">CACHE_WARM_MB 16 → 256</strong></li>
                  <li><span>Memory limit</span><strong className="mono">128Mi</strong></li>
                  <li><span>Container image</span><strong className="mono">python:3.12-slim</strong></li>
                </ul>
              </section>

              <p className="evidence-drawer__note">
                Evidence is presented from local reference state only. No cluster action is available from this drawer.
              </p>
            </div>

            <footer className="evidence-drawer__footer">
              <button className="button button--primary" onClick={closeDrawer} type="button">
                Return to incident
              </button>
            </footer>
          </aside>
        </div>
      )}
    </>
  );
}
