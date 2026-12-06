"use client";

import { useEffect, useRef, useState } from "react";

import type {
  EvidenceIntent,
  EvidencePresentation,
} from "@/lib/presentation/console-state";

import { StatusChip } from "./console-primitives";

type EvidenceDrawerProps = {
  evidence: EvidencePresentation;
  onIntent?: (intent: EvidenceIntent) => void;
};

const focusableSelector = [
  "button:not([disabled])",
  "[href]",
  "input:not([disabled])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  '[tabindex]:not([tabindex="-1"])',
].join(",");

function HighlightedCode({
  highlights,
  value,
}: {
  highlights: readonly string[];
  value: string;
}) {
  if (highlights.length === 0) {
    return value;
  }

  const expression = new RegExp(
    `(${highlights
      .map((highlight) => highlight.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
      .join("|")})`,
    "g",
  );

  return value.split(expression).map((part, index) =>
    highlights.includes(part) ? <mark key={`${part}-${index}`}>{part}</mark> : part,
  );
}

export function EvidenceDrawer({ evidence, onIntent }: EvidenceDrawerProps) {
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

  function recordIntent(type: EvidenceIntent["type"]) {
    onIntent?.({
      type,
      payload: { collectionId: evidence.collectionId },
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
          <h3>① {evidence.title}</h3>
          <span className="mono">{evidence.duration}</span>
        </div>
        <div className="investigation-evidence-tags" aria-label="Evidence summary">
          {evidence.summaryTags.map((tag) => (
            <StatusChip key={tag}><span className="mono">{tag}</span></StatusChip>
          ))}
        </div>
        <pre className="investigation-code"><HighlightedCode highlights={evidence.summaryHighlights} value={evidence.summaryCode} /></pre>
        <span className="sr-only" id="evidence-trigger-description">
          Open the evidence drawer for collection {evidence.collectionId}.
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
                <StatusChip tone={evidence.status.tone}>{evidence.status.label}</StatusChip>
                <span className="mono">{evidence.collectionId} · {evidence.duration}</span>
              </div>

              <section aria-labelledby="evidence-signals-title" className="evidence-drawer__section">
                <h3 id="evidence-signals-title">Observed signals</h3>
                <dl className="evidence-drawer__facts">
                  {evidence.observedSignals.map((signal) => (
                    <div key={signal.label}>
                      <dt>{signal.label}</dt>
                      <dd className="mono">{signal.value}</dd>
                    </div>
                  ))}
                </dl>
                <pre className="investigation-code"><HighlightedCode highlights={evidence.signalHighlights} value={evidence.signalCode} /></pre>
              </section>

              <section aria-labelledby="evidence-context-title" className="evidence-drawer__section">
                <h3 id="evidence-context-title">Change context</h3>
                <ul className="evidence-drawer__list">
                  {evidence.changeContext.map((item) => (
                    <li key={item.label}><span>{item.label}</span><strong className="mono">{item.value}</strong></li>
                  ))}
                </ul>
              </section>

              <p className="evidence-drawer__note">{evidence.localOnlyNotice}</p>
            </div>

            <footer className="evidence-drawer__footer">
              <button className="button button--primary" onClick={closeDrawer} type="button">
                {evidence.returnLabel}
              </button>
            </footer>
          </aside>
        </div>
      )}
    </>
  );
}
