import type { ReactNode } from "react";

// Progressive disclosure: technical provenance (raw files, checksums, record
// locators, retrieval times, how the source order was decided) stays one click
// away, so the change itself gets the attention. Nothing is removed.
export default function TechnicalDetails({
  summary = "Technical details",
  children,
}: {
  summary?: string;
  children: ReactNode;
}) {
  return (
    <details className="technical-details">
      <summary>{summary}</summary>
      {children}
    </details>
  );
}
