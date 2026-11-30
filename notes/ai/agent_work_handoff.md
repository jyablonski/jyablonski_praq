# Agent Work Handoff

Use a **one-shot prompt** when the outcome is clear and easy to verify. Write a **spec** when someone needs to decide what correct behavior looks like. Ask for an **implementation plan** when the approach, sequencing, or rollout deserves review.

## What each document is for

| Artifact | Question it answers | What goes in it |
| ------------------------ | ------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| Proposal | Who needs this, why now, and what should we ship first? | User problem, expected value, v1 scope, and a rough approach. Draft it with the PM or requester. |
| Feature spec | What must be true when the work is done? | Behavior, business rules, edge cases, and acceptance criteria. |
| Technical spec or design | Which technical decisions need to be agreed on? | Interfaces, schemas, service boundaries, and the rationale for consequential design choices. |
| Implementation plan | How will we build, verify, and land the change? | Repo-aware steps, dependencies, validation, and rollout or rollback when relevant. Revise it as you learn more. |

The boundaries flex by team; a technical spec can be exact down to an API field or table grain when consumers rely on it.

For a sales report CSV export, the proposal might say account managers need to work with filtered sales rows in spreadsheets. The spec says the CSV includes all rows matching the filters, across every page, in report sort order. The implementation plan might reuse the existing filtered query on `fct_sales` and test it with a result spanning two pages. Discovering an existing export endpoint changes the plan. Deciding to export only the current page changes the spec.

## Epics and tickets

Open an **epic** early when work spans multiple deliverables or needs coordination. The PM or requester brings the problem, intended users, and what success looks like. Engineering brings feasibility, dependencies, and the cost of different scopes. Agree on v1 together, then record shared requirements on the epic. Use the implementation plan to identify child tickets and their dependencies. Each ticket should have a deliverable someone can verify. A single ticket can contain all the detail a small change needs.

Choose the format by risk, not diff size: how many consumers read the output, how easily the change can be reversed, and how clear correctness is.

| Data engineering work | What to write |
| --------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Low-risk change to an existing SQL model** | One ticket that can serve as the agent’s prompt. Name the model and CTE if known, state the rule, and give an expected result. A one-line change to a shared metric is not low-risk: confirm the rule with its owner first. |
| **New pipeline across ingestion, modeling, and BI** | One epic with a proposal and shared requirements such as grain, freshness, and late-arriving data behavior. Have the agent inspect the repo and propose the delivery sequence. Split into scoped tickets for ingestion, modeling, and BI, with backfill, parity checks, and cutover where applicable. |
| **Report v2 using existing models** | Usually one ticket with a short spec. Link v1 and the mart or BI Explore. Describe what changes for users and which totals should tie out. A cosmetic tweak can be a one-shot prompt. Add a cutover plan when v2 replaces a report teams depend on. |

A cutover plan should name the parity check and its tolerance, how long old and new run side by side, who signs off on the switch, and how to switch back.

## Ticket template

Use the sections that earn their space. For a small SQL change, the rule, model, and one check may be enough.

```markdown
## Goal and context
Who needs this, what do they need to do, and what happens today?

## Expected behavior
What rules determine correctness? Include a concrete example if the rule is easy
to misread. For data work, consider grain, filters, timezones, nulls, late data,
or reruns when they affect the result.

## Scope and constraints
Which deliverable, consumers, and compatibility requirements are in scope?
Record decisions that are binding and link shared requirements from the epic.

## Technical references
Where should the agent start? Name the relevant repo, path, service, model,
DAG, route, or report. Say what each reference shows.

## Verification
What check should run, and what result should it produce?
```

**Example ticket.** The epic already covers who needs this and why, so the goal is one line.

```markdown
## Goal and context
Add a weekly completed-sales view by account (report v2). See the epic.

## Expected behavior
Use the completed-sales definition and reporting timezone from v1. Default to
the last eight complete reporting weeks.

## Scope and constraints
Publish v2 alongside v1. Don't change v1.

## Technical references
`fct_sales` for completed sales. The account activity report shows the week
filter pattern to reuse.

## Verification
For a closed week with identical account filters, the sum of v2's account rows
matches v1's total.
```

## How much implementation detail to give the agent

| Detail | Example wording |
| -------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| Where to look | “Start in `models/marts/sales/fct_sales.sql`. The `completed_orders` CTE applies the status filter.” |
| What pattern to inspect | “See `dags/orders_daily.py` for retry and backfill behavior.” |
| Who owns the behavior | “Airflow ingests orders, dbt owns the revenue definition, and BI reads the published mart.” |
| What the agent must preserve | “Existing consumers depend on one row per `fct_sales.order_id`.” |
| What the agent should verify before adopting | “The fix may belong in the status filter. Check whether the upstream mapping already handles this case.” |

Use repo-relative paths and searchable symbols as starting points. For cross-service work, name the source, owning services, destination, and a neighboring implementation. Let the agent inspect the repo before committing to the full edit list. Put decisions from Slack or meetings directly in the ticket when they affect correctness.

### Binding or suggestion?

If a different implementation passed every acceptance check, would you still reject it? If yes, state the requirement and explain who or what depends on it. If no, label the approach as a suggestion or leave the choice open. Then ask whether a plausible change could pass CI and still get the business result wrong. Turn that case into a check with an expected result.

## Making documents usable by the agent

- **Put them where the agent can read them.** If the agent can't read it, it doesn't exist. When the epic lives in a tracker the agent can't access, copy the binding requirements into the ticket or a markdown file in the repo. Put durable repo conventions in `CLAUDE.md` or `AGENTS.md` instead of repeating them in every ticket.
- **Let the agent draft the plan, and review it.** For multi-step work, have the agent inspect the repo and draft the implementation plan, then have a human review sequencing, scope, and anything that touches shared consumers before code is written.
- **Decide what happens to the spec after it ships.** Böckeler distinguishes spec-first (written for the task, then discarded) from spec-anchored (kept and updated as the feature evolves). A stale spec in the repo misleads the next agent, so either update it with each change or archive it.
