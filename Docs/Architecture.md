# Architecture

Detailed system architecture for **Groww Weekly Review Pulse**, derived from [ProblemStatement.md](./ProblemStatement.md).

## 1. Purpose

Turn raw, public Google Play reviews for **Groww** (`com.nextbillion.groww`) into a **weekly one-page pulse** that Product, Support, and Leadership can scan in minutes, then deliver that pulse through familiar surfaces:

| Surface | Purpose |
| --- | --- |
| **Google Docs** | Durable, shareable written pulse |
| **Gmail** | Draft email to self/alias containing the note or a link to the Doc |

Credentials and Google REST wiring are **not** owned by this system. Docs and Gmail are accessed via **MCP (Model Context Protocol)** servers.

| | |
| --- | --- |
| Product | Groww — Stocks, Mutual Fund, IPO |
| Package | `com.nextbillion.groww` |
| Store listing | https://play.google.com/store/apps/details?id=com.nextbillion.groww&hl=en_IN |

---

## 2. Goals and non-goals

### Goals

- Ingest about **8–12 weeks** of public Groww Play Store reviews.
- Cluster into **at most 5 themes**; highlight **top 3** in the pulse.
- Produce a scannable note (target **≤250 words**) with:
  - Top themes
  - **3 verbatim** user quotes (no invented wording)
  - **3 action ideas** grounded in those themes
- Publish the note to **Google Docs** via MCP.
- Create a **Gmail draft** via MCP with the note or a clear pointer to the Doc.
- Keep all artifacts **PII-free**.

### Non-goals

- Building a custom Google OAuth client or direct Docs/Gmail REST integration as the primary path.
- Scraping behind Play Store logins or any ToS-violating automation.
- Real-time or continuous review streaming (batch weekly pulse is enough).
- Storing or displaying reviewer identities, emails, device IDs, or other PII.
- Automating the *send* of the email (draft only; a human sends).

---

## 3. Stakeholders and outputs

| Audience | How they use the system |
| --- | --- |
| Product / Growth | Prioritize fixes from ranked themes and action ideas |
| Support | Align messaging with verbatim user language |
| Leadership | One-page health check without reading raw reviews |

**Primary artifacts**

1. Weekly pulse document (Google Docs)
2. Draft email (Gmail) pointing to or containing that pulse

---

## 4. System context

```text
                    ┌──────────────────────────────────────┐
                    │         Weekly Pulse System          │
                    │                                      │
  Public review ───▶│  Ingest → Sanitize → Theme → Compose │───▶ Google Docs (MCP)
  export (CSV/JSON) │                                      │───▶ Gmail draft (MCP)
                    └──────────────────────────────────────┘
                                      ▲
                                      │
                         MCP servers (auth + HTTP owned
                         by environment / course tooling)
```

**External systems**

| System | Role | Integration style |
| --- | --- | --- |
| Public review export | Source of truth for ratings, text, dates | File/API export only (no login scrape) |
| Google Docs MCP | Create or update pulse document | MCP tool calls |
| Gmail MCP | Create draft to self/alias | MCP tool calls |

---

## 5. Logical architecture

```text
┌─────────────┐   ┌─────────────┐   ┌──────────────┐   ┌──────────────┐   ┌────────────────┐
│ 1. Ingest   │──▶│ 2. Sanitize │──▶│ 3. Cluster   │──▶│ 4. Compose   │──▶│ 5. Deliver     │
│             │   │             │   │              │   │              │   │                │
│ Load export │   │ Strip PII   │   │ ≤5 themes    │   │ Pulse note   │   │ Docs MCP       │
│ Normalize   │   │ Anonymize   │   │ Rank top 3   │   │ Quotes+acts  │   │ Gmail MCP      │
│ Filter 8–12 │   │ quotes      │   │              │   │ ≤250 words   │   │                │
│ weeks       │   │             │   │              │   │              │   │                │
└─────────────┘   └─────────────┘   └──────────────┘   └──────────────┘   └────────────────┘
```

Each stage has a clear contract: structured data in, structured data out. Delivery never sees raw PII.

---

## 6. Pipeline stages

### 6.1 Ingest — Review importer

**Responsibility:** Load public Groww reviews and normalize them for downstream stages.

**Inputs**

- Public export (CSV, JSON, or equivalent) covering roughly the last **8–12 weeks**
- Package filter: `com.nextbillion.groww` (when the export includes multiple apps)

**Expected fields (normalize whatever the export provides)**

| Field | Description | Required |
| --- | --- | --- |
| `rating` | Star rating (1–5) | Preferred |
| `title` | Review title | Optional |
| `text` | Review body | Required for theming and quotes |
| `date` | Review date | Required for window filter |

**Processing**

1. Parse the export into records.
2. Drop empty-body reviews (cannot theme or quote).
3. Filter to the configured date window (default: last 8–12 weeks).
4. Emit a list of **NormalizedReview** objects.

**Outputs:** `NormalizedReview[]`

**Constraints**

- Source must be a **public review export**.
- No scraping behind store logins; no ToS-violating automation.

---

### 6.2 Sanitize — PII scrubber

**Responsibility:** Ensure no identifiable reviewer data enters themes, quotes, Docs, or Gmail.

**Rules**

| Remove / redact | Examples |
| --- | --- |
| Usernames / display names | Reviewer handle if present in the export |
| Emails | `user@example.com` patterns in text |
| Phone numbers | Common phone patterns |
| Device / account IDs | Device IDs, account numbers if present |
| Other PII | Names, addresses, order IDs when clearly identifying |

**Processing**

1. Drop identity columns from the export (never carry them forward).
2. Scan `title` / `text` for PII patterns; redact to placeholders (for example `[redacted]`).
3. Quotes selected later must use **scrubbed** text only.

**Outputs:** `SanitizedReview[]` (same shape as normalized, identity-free)

---

### 6.3 Cluster — Theme clusterer

**Responsibility:** Group reviews into a small set of product-relevant themes.

**Hard limit:** **Maximum 5 themes** total.

**Suggested Groww-oriented theme catalog** (pick or adapt what fits the data)

| Theme | Typical signals |
| --- | --- |
| Onboarding | Signup, account open, first-time UX |
| KYC | Identity verification, documents, delays |
| Payments | Deposits, UPI, bank linking, charges |
| Statements / portfolio | Holdings, reports, accuracy, clarity |
| Withdrawals | Payouts, timing, failures |

Themes are illustrative. The clusterer should prefer labels that match actual review language.

**Processing**

1. Assign each review to one primary theme (or an “Other” bucket that is merged or dropped to stay ≤5).
2. Compute **prominence** per theme, for example:
   - review count
   - optionally weighted by low ratings (1–2★) for urgency
3. Rank themes; select **top 3** for the written pulse.
4. Within top themes, retain candidate quote snippets (verbatim, already scrubbed).

**Outputs**

```text
ThemeClusterResult {
  themes: Theme[]           // length ≤ 5
  topThemes: Theme[]        // length ≤ 3
  quoteCandidates: Quote[]  // scrubbed, verbatim
}
```

---

### 6.4 Compose — Pulse composer

**Responsibility:** Distill clusters into a one-page weekly note.

**Required sections**

1. **Top themes** — what people are talking about most (top 3)
2. **Real user quotes** — exactly **3** verbatim snippets (no invented wording)
3. **Action ideas** — exactly **3** concrete next steps grounded in the themes

**Quality rules**

| Rule | Detail |
| --- | --- |
| Length | Scannable; **≤250 words** where applicable |
| Quotes | Verbatim from scrubbed reviews; anonymous |
| Actions | Specific and theme-grounded (not generic advice) |
| Audience | Readable by Product, Support, and Leadership |

**Suggested pulse skeleton**

```text
Groww Weekly Review Pulse — {week_ending_date}

Top themes
1. {theme_1} — {1–2 sentence summary}
2. {theme_2} — …
3. {theme_3} — …

What users said
• "{quote_1}"
• "{quote_2}"
• "{quote_3}"

Action ideas
1. {action_1}
2. {action_2}
3. {action_3}
```

**Outputs:** `WeeklyPulse` (structured fields + rendered markdown/plain text for Docs and email)

---

### 6.5 Deliver — Docs publisher and Gmail drafter (MCP)

**Responsibility:** Push the pulse to stakeholder surfaces without custom Google API clients.

#### Google Docs (MCP)

| Step | Behavior |
| --- | --- |
| Create or update | New doc per week, or overwrite a known “latest pulse” doc |
| Content | Full weekly pulse text |
| Result | Document URL / ID for sharing and for the email |

#### Gmail (MCP)

| Step | Behavior |
| --- | --- |
| Create draft | To self or configured alias |
| Body | Full pulse **or** short summary + clear link/pointer to the Doc |
| Send | **Not** automatic — draft only |

**MCP-first rule:** Use environment-provided Docs and Gmail MCP tools. Do **not** implement bespoke OAuth + REST as the primary integration path.

**Outputs**

- Google Doc reference (URL/ID)
- Gmail draft ID / confirmation

---

## 7. Component map

| Component | Stage | Responsibility | Key constraints |
| --- | --- | --- | --- |
| Review importer | Ingest | Parse export, normalize, date-filter | Public export only |
| PII scrubber | Sanitize | Strip identity; redact in-text PII | No PII in any artifact |
| Theme clusterer | Cluster | ≤5 themes; rank top 3 | Max 5 / pulse top 3 |
| Pulse composer | Compose | Themes + 3 quotes + 3 actions | ≤250 words, verbatim quotes |
| Docs publisher | Deliver | Create/update Doc via MCP | MCP-only primary path |
| Gmail drafter | Deliver | Create draft via MCP | Draft to self/alias |

---

## 8. Data model

### 8.1 Normalized / sanitized review

```text
Review {
  id:            string          // synthetic local id (not store identity)
  rating:        number | null   // 1–5
  title:         string | null
  text:          string          // scrubbed body
  date:          date
  source_app:    "com.nextbillion.groww"
}
```

### 8.2 Theme

```text
Theme {
  name:          string
  description:   string
  review_ids:    string[]
  count:         number
  prominence:    number          // ranking score
  avg_rating:    number | null   // optional signal
}
```

### 8.3 Quote

```text
Quote {
  text:          string          // verbatim, scrubbed
  theme:         string
  rating:        number | null
  review_id:     string          // internal only; never published as identity
}
```

### 8.4 Weekly pulse

```text
WeeklyPulse {
  week_ending:   date
  product:       "Groww"
  themes:        ThemeSummary[3]   // top 3
  quotes:        Quote[3]
  actions:       string[3]
  word_count:    number
  rendered_text: string            // Docs / email body
}
```

### 8.5 Delivery result

```text
DeliveryResult {
  doc_id:        string | null
  doc_url:       string | null
  draft_id:      string | null
  recipient:     string            // self or alias
}
```

---

## 9. End-to-end sequence

```text
Operator / agent
    │
    ├─▶ load public Groww review export (8–12 weeks)
    │
    ├─▶ sanitize reviews (drop identity, redact PII in text)
    │
    ├─▶ cluster into ≤5 themes; select top 3 + quote candidates
    │
    ├─▶ compose WeeklyPulse (themes, 3 quotes, 3 actions, ≤250 words)
    │
    ├─▶ MCP: create/update Google Doc with rendered_text
    │         ◀── doc_url
    │
    └─▶ MCP: create Gmail draft (pulse or link to doc)
              ◀── draft_id
```

**Definition of done** (from the problem statement):

1. Recent Play Store reviews pulled (within rules).
2. Clustered and distilled into a one-page weekly note.
3. Note available in Google Docs.
4. Draft email created in Gmail with the note or a pointer to it.

---

## 10. Integration architecture (MCP)

```text
┌────────────────────┐         ┌─────────────────────┐
│ Pulse System       │         │ MCP Host / Runtime  │
│                    │  tools  │                     │
│ Docs publisher ────┼────────▶│ Google Docs MCP     │──▶ Google Docs
│ Gmail drafter  ────┼────────▶│ Gmail MCP           │──▶ Gmail
└────────────────────┘         └─────────────────────┘
```

**Design principles**

- Auth and HTTP live in MCP servers, not in application code.
- Application (or agent) only invokes MCP tools: create/update doc, create draft.
- Choose Docs/Gmail MCP servers **provided by the environment**; requirement is MCP-first, not “call Google APIs manually.”

**Failure modes to handle**

| Failure | Suggested behavior |
| --- | --- |
| MCP unavailable | Fail delivery with a clear error; keep a local pulse artifact for retry |
| Doc create fails | Do not claim success; retry or surface the error before email |
| Draft create fails | Doc may still succeed; report partial success and retry the draft |
| Empty review set | Abort compose; do not invent themes or quotes |

---

## 11. Cross-cutting concerns

### 11.1 Privacy

- Never persist usernames, emails, device IDs, or other reviewer identifiers in pulse artifacts.
- Quotes are anonymous and scrubbed.
- Internal `review_id` is synthetic/local and is not published as a personal identifier.

### 11.2 Compliance / ToS

- Reviews: **public exports only**.
- No login-gated scraping or automation that violates Play Store terms.

### 11.3 Content integrity

- Quotes must be **verbatim** from reviews (post-redaction only for PII spans).
- Do not fabricate user wording to fill the “3 quotes” requirement. If fewer usable quotes exist, surface that gap rather than inventing text.

### 11.4 Length and scannability

- Composer enforces structure and a **≤250 word** budget for the note body.
- Prefer short theme summaries and concrete actions over long narrative.

---

## 12. Suggested repository layout

```text
Project-M3-AiAgent+MCP/
├── Docs/
│   ├── ProblemStatement.md
│   ├── ProblemStatement.txt
│   └── Architecture.md
├── data/
│   └── reviews/                 # public exports (gitignored if sensitive)
├── src/
│   ├── ingest/
│   │   └── importer.py
│   ├── sanitize/
│   │   └── pii.py
│   ├── cluster/
│   │   └── themes.py
│   ├── compose/
│   │   └── pulse.py
│   └── deliver/
│       ├── docs_mcp.py
│       └── gmail_mcp.py
├── templates/
│   └── weekly_pulse.md
└── README.md
```

*(Language and filenames are illustrative; adapt to the stack chosen for implementation.)*

---

## 13. Configuration (logical)

| Setting | Example | Purpose |
| --- | --- | --- |
| `app_package` | `com.nextbillion.groww` | Scope reviews to Groww |
| `lookback_weeks` | `8`–`12` | Ingest window |
| `max_themes` | `5` | Cluster hard cap |
| `top_themes` | `3` | Pulse section size |
| `quote_count` | `3` | Required quotes |
| `action_count` | `3` | Required actions |
| `max_words` | `250` | Pulse length budget |
| `docs_title_pattern` | `Groww Weekly Pulse — {date}` | Doc naming |
| `gmail_to` | self / alias | Draft recipient |

---

## 14. Constraints → architecture mapping

| Constraint (problem statement) | Architecture response |
| --- | --- |
| Public review exports only | Importer accepts exports; no login scrape path |
| ≤5 themes; pulse top 3 | Clusterer capped at 5; composer uses ranked top 3 |
| ≤250 words / scannable | Composer validates word count + fixed template |
| No PII | Sanitize stage before cluster / compose / deliver |
| Verbatim quotes only | Quote selection from scrubbed review text only |
| Docs + Gmail via MCP | Dedicated deliver adapters; no primary custom OAuth/REST |
| Auth not owned by app | MCP servers own credentials and HTTP |
| Draft email to self/alias | Gmail MCP creates draft; send left to human |

---

## 15. Acceptance checklist

Verified via Phase 6 E2E (`python -m src`; see [phase6-acceptance.md](./phase6-acceptance.md)):

- [x] Public Groww reviews imported for ~8–12 weeks (`rating`, `title`, `text`, `date` as available)
- [x] Reviews sanitized (no PII in downstream artifacts)
- [x] Reviews grouped into **≤5** themes
- [x] Weekly note generated with **top 3 themes**, **3 quotes**, **3 action ideas**
- [x] Note is scannable and within **≤250 words** where applicable
- [x] No PII in the note, the Doc, or the email
- [x] Pulse written to **Google Docs** via MCP
- [x] **Gmail draft** created via MCP containing the note or a clear pointer to the Doc
