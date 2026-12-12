# Problem Statement

Canonical project context for **Groww Weekly Review Pulse**. Source brief: [ProblemStatement.txt](./ProblemStatement.txt).

## Project

Build a weekly review pulse for the **Groww** platform.

| | |
| --- | --- |
| Product | Groww — Stocks, Mutual Fund, IPO |
| Store listing | [Groww on Google Play](https://play.google.com/store/apps/details?id=com.nextbillion.groww&hl=en_IN) |
| Package | `com.nextbillion.groww` |
| Written pulse | Google Docs |
| Delivery | Gmail draft to yourself (or an alias) |
| Integration style | MCP (Model Context Protocol) — not a custom Google OAuth + REST client |

Reviews are already public. This project aggregates, themes, summarizes, and delivers that insight. It does not handle credentials or REST wiring itself.

## Goal

Turn raw mobile-store feedback into a weekly pulse the team can scan in minutes:

- what users care about
- what they actually said
- what to do next

## End-to-end flow

Done means all four of these:

1. Pull recent Play Store reviews for Groww, within the rules below.
   - App: https://play.google.com/store/apps/details?id=com.nextbillion.groww&hl=en_IN
2. Cluster them into a small set of themes and distill a one-page weekly note.
3. Put that note where stakeholders can read it (Google Docs).
4. Create a draft email to yourself (or an alias) that contains or links to that pulse (Gmail).

## Deliverables

The weekly one-page pulse must include:

- **Top themes** — what people are talking about most
- **Real user quotes** — verbatim snippets from reviews, no invented wording
- **Three action ideas** — concrete next steps grounded in the themes

Finally: a draft email containing this weekly note, or a clear pointer to it.

## Who this helps

| Audience | Why |
| --- | --- |
| Product / Growth | Prioritize fixes and improvements from real signals |
| Support | Align messaging with what users are actually saying |
| Leadership | One-page health check without drowning in raw reviews |

## What must be built

1. Import reviews from roughly the last **8–12 weeks** (fields such as rating, title, text, date — whatever the export provides).
2. Group reviews into **at most 5 themes**. Examples that may fit Groww: onboarding, KYC, payments, statements, withdrawals. Pick themes that match the product and the reviews.
3. Generate a weekly one-page note with:
   - **Top 3 themes** (a subset of the clustered themes, as appropriate)
   - **3 user quotes**
   - **3 action ideas**
4. Draft an email with the note to yourself or an alias.

## Integrations: Google Docs and Gmail via MCP

Use MCP servers for Google Docs and Gmail — for example, creating or updating the pulse document and creating the draft message — rather than integrating Google APIs directly. Do not build a bespoke OAuth client and REST client as the primary integration path.

MCP servers expose tools the agent or app can call. Lean on that pattern so Docs and Gmail stay consistent with the course tooling and avoid duplicating auth and HTTP plumbing.

Choose MCP servers or connectors the environment provides for Docs and Gmail. The requirement is MCP-first, not “call Google APIs manually.”

| Surface | What the system does |
| --- | --- |
| Google Docs | Create or update the written weekly pulse stakeholders can read |
| Gmail | Create a draft to yourself or an alias that contains the note or a clear pointer to it |

## Key constraints

- **Reviews.** Use public review exports only. No scraping behind store logins. No automation that violates store terms of service.
- **Themes.** Maximum 5 themes for clustering. The written pulse highlights the top 3.
- **Length.** Keep the note scannable and ≤250 words where applicable.
- **Quotes.** Verbatim snippets only. Do not invent user wording.
- **Privacy.** Do not include PII. No usernames, emails, device IDs, or other identifiable reviewer data in any artifact. Quotes must be anonymous and stripped as needed.
- **Auth.** Do not own Google credentials or REST wiring. Docs and Gmail go through MCP.

## Acceptance

- [ ] Recent public Play Store reviews for Groww are imported (about the last 8–12 weeks; rating, title, text, date as the export provides).
- [ ] Reviews are clustered into at most 5 themes.
- [ ] A one-page weekly note exists with the top 3 themes, 3 verbatim quotes, and 3 action ideas.
- [ ] The note is scannable and within ≤250 words where applicable.
- [ ] No PII appears in the note, the Doc, or the email.
- [ ] The pulse is in Google Docs, written via MCP.
- [ ] A Gmail draft to yourself or an alias contains the note or a clear pointer to it, created via MCP.
