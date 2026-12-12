export type Theme = {
  name: string
  count: number
  avgRating: number
  prominence: number
  summary: string
}

export type Pulse = {
  title: string
  asOf: string
  lookbackWeeks: number
  wordCount: number
  themes: Theme[]
  quotes: string[]
  actions: string[]
  markdown: string
}

export const samplePulse: Pulse = {
  title: 'Groww Weekly Review Pulse',
  asOf: '2026-12-11',
  lookbackWeeks: 10,
  wordCount: 202,
  themes: [
    {
      name: 'Payments',
      count: 7,
      avgRating: 2.7,
      prominence: 9.0,
      summary:
        'UPI deposits, bank linking, autopay, charges, and fund adds.',
    },
    {
      name: 'KYC',
      count: 6,
      avgRating: 2.3,
      prominence: 8.0,
      summary:
        'Identity verification, Aadhaar/PAN uploads, and KYC delays.',
    },
    {
      name: 'Onboarding & app experience',
      count: 6,
      avgRating: 2.5,
      prominence: 7.5,
      summary:
        'Signup/OTP, first-run UX, IPO apply, and trading/app stability.',
    },
  ],
  quotes: [
    'Bank linking fails every time I try to set up autopay for SIPs. Error is generic and retry does nothing.',
    'Identity verification has been stuck on pending for almost a week. I cannot start SIPs until this clears and there is no ETA.',
    'Account creation keeps asking for the same details again after OTP. Had to restart signup twice.',
  ],
  actions: [
    'Product: add a clear post-UPI state (success / pending / reversed) with amount and timestamp.',
    'Product: show explicit KYC rejection reasons and a live status/ETA after Aadhaar/PAN upload.',
    'Product: cut redundant signup fields after OTP and shorten steps to first portfolio view.',
  ],
  markdown: `# Groww Weekly Review Pulse — 2026-12-11

## Top themes

1. **Payments** — 7 reviews this window (avg 2.7★; prominence 9.0). UPI deposits, bank linking, autopay, charges, and fund adds.
2. **KYC** — 6 reviews this window (avg 2.3★; prominence 8.0). Identity verification, Aadhaar/PAN uploads, and KYC delays. Low ratings point to urgency for Product and Support.
3. **Onboarding & app experience** — 6 reviews this window (avg 2.5★; prominence 7.5). Signup/OTP, first-run UX, IPO apply, and trading/app stability. Low ratings point to urgency for Product and Support.

## What users said

- "Bank linking fails every time I try to set up autopay for SIPs. Error is generic and retry does nothing."
- "Identity verification has been stuck on pending for almost a week. I cannot start SIPs until this clears and there is no ETA."
- "Account creation keeps asking for the same details again after OTP. Had to restart signup twice."

## Action ideas

1. Product: add a clear post-UPI state (success / pending / reversed) with amount and timestamp.
2. Product: show explicit KYC rejection reasons and a live status/ETA after Aadhaar/PAN upload.
3. Product: cut redundant signup fields after OTP and shorten steps to first portfolio view.
`,
}
