# Decision 1 • Separate user guides from operational instructions

[Architecture](../overview.md) · [Maintenance](../maintenance.md)

**Status** Accepted for the documentation restructure.

## Context

A developer needs to locate the right command and understand its consequences. A dispatched role needs the minimum applicable instructions and exact evidence requirements. Installed projects may contain the skills and helpers without the source repository's manual.

## Decision

Keep the editable user guides in [docs](../../README.md). Publish them together as the self-contained `RFlow-Documentation.html` at the repository root. The [build](../maintenance.md#build-the-offline-manual) renders flowcharts ahead of time so readers can open the file locally without a server. Generate the four reference pages from the discovery manifest, flag registry, settings menu, resolver, schema and bundled catalogs. Keep explanations and worked examples under editorial review.

Operational instructions remain beside their skills. A role follows direct references from its entry point. The optional [contract index](../../../.agents/skills/_rflow_shared/README.md) helps investigate ambiguous ownership, with no mandatory discovery step.

## Consequences

Users can browse references offline. Changes to public definitions require regeneration and review of the resulting diff. Existing bookmarks retain their destinations through section links. Validation needs a full development checkout. Ordinary skill use has no dependency on generation or on this manual.
