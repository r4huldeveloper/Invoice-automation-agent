# Invoice Automation Agent — Build Roadmap

**Goal:** A zero-cost, client-agnostic invoice extraction system. Client sends an invoice (photo/PDF) via email or WhatsApp → system extracts clean structured data → writes to their Google Sheet → sends a batch confirmation → tracks everything for monitoring. Built once, plug-and-play for any new client.

---

## 1. Tech stack (all free tier)


| Component                         | Tool                             | Why                                                          |
| --------------------------------- | -------------------------------- | ------------------------------------------------------------ |
| Orchestration                     | n8n (self-hosted, Docker)        | Free, visual, flexible workflow engine                       |
| Hosting                           | Oracle Cloud Free Tier VM        | Genuinely free forever, always-on (needed for live triggers) |
| Text extraction (image)           | Paddle OCR (not **Tesseract)**   | Free, decent accuracy on printed invoices                    |
| Text extraction (PDF, text-based) | PyMuPDF / pdfplumber             | Free, more accurate than OCR when PDF has real text layer    |
| Structuring / JSON extraction     | Groq API (free tier)             | Fast, free LLM inference                                     |
| Storage / client-facing output    | Google Sheets (one per client)   | Zero learning curve for client, free                         |
| Raw file backup                   | Google Drive folder (per client) | Free, keeps originals for verification                       |
| Client notification               | Telegram Bot API                 | Free, simple, reliable delivery                              |
| Client mapping / config           | Google Sheet or n8n static data  | Maps sender email/number → client name → Sheet ID            |


---



## 2. Architecture overview

```
Client (email/WhatsApp)
      │
      ▼
Input trigger (n8n: email polling or webhook)
      │
      ▼
Identify client (match sender → client mapping table)
      │
      ▼
Backup raw file → Google Drive (client's folder)
      │
      ▼
Extract text (Paddle ocr for images / n8n internal extract text tool for text-PDFs)
      │
      ▼
Structure via Groq (raw text → clean JSON: invoice#, date, vendor, amount, GST)
      │
      ▼
Write row → Client's Google Sheet (status = Pending)
      │
      ▼
Log run (success/fail) → n8n execution log + alert to you on failure
      │
      ▼
End of day: Batch summary → Telegram → client confirms/rejects
```

---



## 3. Build phases



### Phase 1 — Core pipeline (single test client)

- [x] Install Docker, run n8n locally
- [x] Create Groq API key
- [x] Build client mapping sheet (email/number → name → Sheet ID → Drive folder ID)
- [x] Set up email trigger node in n8n (IMAP or Gmail node)
- [x] Add "identify client" step (lookup sender against mapping table; unknown sender → alert you, don't process)
- [x] Add raw file backup step (save original to Drive before any processing)
- [x] Add extraction step:
  - If PDF with text layer → n8n(built in)
  - If image or scanned PDF → Tesseract
- [x] Add Groq structuring step — prompt should output strict JSON: `{invoice_number, date, vendor, amount, gst_number, tax_breakdown, confidence_notes}`
- [x] Write to Google Sheet (append row, status = Pending)
- [x] Test on 10-15 real/sample invoices (mix of clean and messy) — track accuracy manually



### Phase 2 — Confirmation & monitoring

- [x] Build Telegram bot (BotFather, free)
- [x] Add daily batch summary trigger (e.g. 6 PM cron in n8n) — sends count + total + link to Sheet
- [x] Add exception flagging — if Groq confidence is low or fields missing, flag that row specifically for review instead of batch-approving
- [x] Add failure alerting — any pipeline step fails → Telegram alert to you (not the client)
- [ ] Review n8n's built-in execution log weekly — track success/fail rate



### Phase 3 — Deploy for live demo/client

- [ ] Set up Oracle Cloud Free Tier VM
- [ ] Deploy n8n via Docker on the VM (so it's always-on, not dependent on your laptop)
- [ ] Point email trigger to a dedicated business inbox (e.g. [invoices@yourbusiness.com](mailto:invoices@yourbusiness.com))
- [ ] Add new client = add one row to mapping table + create their Sheet/Drive folder (this is the "plug and play" part)
- [ ] Record 60-second demo video: invoice in → clean data out



### Phase 4 — Hardening (once you have 1-2 real clients)

- [ ] Add duplicate detection (same invoice sent twice shouldn't create two rows)
- [ ] Add basic validation (GST number format check, date format check) before writing to Sheet
- [ ] Build simple accuracy tracker (log AI output vs. human-corrected value) to generate your "X% accurate" proof point for sales

---



## 4. Client deliverables (what they actually see, and when)


| Frequency | Deliverable                                                          | Effort           |
| --------- | -------------------------------------------------------------------- | ---------------- |
| Real-time | Sheet auto-updates as invoices are processed                         | Zero (automated) |
| Daily     | Telegram batch summary (count + total, ask for bulk confirm)         | Zero (automated) |
| Weekly    | Short personal check-in message (builds trust, catches issues early) | ~5 min manual    |
| Monthly   | "Monthly summary" tab in the same Sheet (auto-calculated)            | Zero after setup |


**Key decision: one Sheet per client, two tabs, not separate reports/PDFs.**

- Tab 1 — "All invoices": every row = one invoice (date, invoice#, vendor, amount, GST, status, source file link)
- Tab 2 — "Monthly summary": auto-calculated via Sheet formulas (SUMIF/COUNTIF) off Tab 1 — total processed, purchase vs sales split, vendor-wise breakdown, GST summary, pending count

Client gets **one link**, not a bundle of files. Don't manually generate separate weekly/monthly reports — let Sheet formulas do it so there's zero ongoing manual work per client.

- [ ] Build "Monthly summary" tab template with SUMIF/COUNTIF formulas referencing Tab 1
- [ ] (Optional, once you have 3-4 clients) Connect Sheet to Looker Studio (free) for a read-only visual dashboard link — adds a "premium" feel with no extra coding

---



## 5. Internal monitoring & logging (for you, across all clients)

Phase 2 covers per-run logging (did this one invoice succeed or fail). This section is the layer above that — a single place where you can see how the *whole business* is doing, not just one workflow run.

**Build one "Ops tracker" Google Sheet (separate from client sheets) with these tabs:**

- **Tab 1 — Client registry**: client name, sender email/number, Sheet ID, Drive folder ID, date onboarded, status (active/paused). This doubles as your client mapping table from Section 3.
- **Tab 2 — Run log**: every pipeline execution across every client — timestamp, client name, success/fail, which step failed (if any), invoice amount, confidence flag. n8n can append a row here automatically at the end of every workflow run (in addition to its own internal execution history) — this gives you one central log instead of digging through n8n per client.
- **Tab 3 — Accuracy tracker**: for a sample of invoices each week, log AI-extracted value vs. human-corrected value. This builds your real "X% accurate" number over time — useful for sales pitches and for catching if accuracy degrades on a specific client's invoice format.
- **Tab 4 — Business summary** (auto-calculated via formulas off Tabs 1–3): total active clients, total invoices processed this month across all clients, overall success rate, which client has the most failures/flags (tells you where to focus support time).
- **Tab 5 — AI performance metrics** (specifically tracks AI/Groq output quality, separate from general run success/fail):
  - Per-field accuracy — track invoice_number, date, vendor, amount, and GST accuracy *separately*, not as one blended number. A single "92% accurate" figure hides which field is actually failing — if GST extraction is at 80% while everything else is at 98%, that's the one thing worth fixing in the prompt, and a blended score would never show you that.
  - Confidence trend over time, per client — weekly average confidence score. Lets you catch drift early (e.g. a client starts using a new vendor whose invoice layout confuses the model, and confidence quietly drops before anyone notices).
  - Prompt version tag — log which version of the Groq prompt (versioned in GitHub per Section 10) was active for each week's data, so a sudden accuracy dip can be traced to a specific prompt edit instead of guessed at.
  - Groq call volume — rough daily/weekly count, mainly to watch against free-tier rate limits before they become a live-client problem, not for billing.

**Turning this into an actual visual dashboard (not just sheet rows):**
Connect Tabs 2, 3, and 5 to Looker Studio (free, syncs live from Sheets) for real charts — an accuracy trend line, a per-field accuracy bar chart, a confidence-over-time view. This is for your own internal use, separate from the optional client-facing dashboard mentioned in Section 4. Not essential at 1-3 clients (the raw tabs are fast enough to eyeball); worth setting up once you're past ~5 clients and scrolling rows stops being efficient.

- [ ] Add Tab 5 (AI performance metrics) with per-field accuracy columns
- [ ] Tag each week's accuracy data with the active prompt version
- [ ] (Once 5+ clients) Connect Tabs 2/3/5 to Looker Studio for a visual internal dashboard

**Alerting (already free, just wire it up):**

- n8n → Telegram alert to yourself (not client) on: pipeline failure, unknown sender, low-confidence extraction
- Weekly reminder (n8n cron) to check Tab 4 — 5 minutes, tells you if anything's trending wrong before a client complains

**Why this matters for you specifically:** once you have 3+ clients, you can't manually remember "did Client B's invoices go through today." This Ops tracker is what turns the business from "watch it constantly" to "get pinged only when something's actually wrong" — the same logic as the client-facing exception-only approval, applied to your own oversight.

- [ ] Build Ops tracker Sheet (4 tabs above)
- [ ] Add "log to Ops tracker" step at the end of every client's n8n workflow
- [ ] Set up weekly Telegram reminder to review Tab 4

---



## 6. Prerequisites, credentials & risks to know upfront

These aren't pipeline steps — they're things you need to arrange or be aware of before/while building, so they don't surprise you mid-way.

**Accounts/credentials you'll need to set up (once, before Phase 1):**

- [x] Google account with API access enabled for Sheets + Drive (needs a Google Cloud project + OAuth credentials or a service account — this step trips people up most, budget extra time for it)
- [x] Business email address to receive client invoices (e.g. a free Gmail alias, or a real domain email if you want it to look professional — domain costs ~₹500-1000/year if you go that route, otherwise a plain Gmail works for MVP)
- [ ] Telegram bot token (via @BotFather — 2 minutes, no cost)
- [ ] Groq API key + awareness of free tier rate limits (fine for 1-2 pilot clients' volume; if invoices spike, requests can get throttled — check Groq's current limits before relying on it for a live client)
- [ ] Oracle Cloud Free Tier account (requires a valid card for verification even though the tier itself is free — this is standard for cloud providers, no charge unless you exceed free limits)

**Real risks, stated plainly (so you're deciding with eyes open, not surprised later):**

- **Client financial data is sensitive.** You'll be handling GST numbers, vendor names, amounts — treat this with basic care: don't leave Sheets publicly shared, don't paste real client data into random tools while testing/debugging. This isn't a compliance lecture, just a practical safeguard.
- **Free tier is not guaranteed forever** — Groq, Oracle, and Google's free quotas can change or throttle. Fine for pilot/early clients; if you scale past ~10-15 active clients, revisit whether you still fit inside free limits.
- **Single point of failure** — everything runs on one Oracle VM. If it goes down (rare, but possible), all clients' processing pauses until you fix it. For a solo pilot this is an acceptable risk; just know it exists rather than assuming 100% uptime.
- **Invoice format variety** — different vendors have wildly different invoice layouts. Accuracy that looks great on your test batch can drop when a client's vendors use unfamiliar formats. This is why the accuracy tracker (Section 5) and human confirmation step exist — expect ongoing tuning per client, not a one-time perfect setup.
- **No formal client agreement covered here** — this roadmap is purely technical. Before onboarding a paying client, have at least a simple written understanding (even a WhatsApp message confirming) of what you're responsible for if data is wrong, and that they're expected to spot-check before filing anything with a regulator (GST returns etc.). This protects both of you.

**Before going live with any new client — QA gate (don't skip):**

- [ ] Run their actual invoices (not generic samples) through the full pipeline in test mode first
- [ ] Manually verify at least 10 processed invoices against originals
- [ ] Confirm Telegram alerts and batch summary are reaching you/them correctly
- [ ] Only then point their real inbox/number at the live workflow

---



## 7. Client onboarding checklist (repeatable, plug-and-play)

1. Add client's sender email/WhatsApp number to mapping table
2. Create their Google Sheet from a template (copy master template, rename)
3. Create their Drive backup folder
4. Send them the fixed inbox address / WhatsApp number to send invoices to
5. Add them to the Telegram bot's client list for batch summaries
6. Test with 2-3 real invoices before going live

---



## 8. Groq prompt starting point (structuring step)

Use a strict system prompt that forces JSON-only output, defines every field explicitly, and instructs the model to flag uncertainty rather than guess (e.g. include a `confidence_notes` field per invoice, and leave a field `null` if unclear instead of inventing a value). Test this prompt against your messiest sample invoices first, not your cleanest ones — that's where it'll break.

---



## 9. What NOT to build yet

- No custom database (Sheets is enough until a client outgrows it)
- No React dashboard / web UI (Sheets + Telegram is the MVP interface)
- No TDS/Form 16/tax-document processing (higher legal risk, save for later)
- No WhatsApp Business API (paid, complex) — start with email only, add WhatsApp once you have paying clients who need it

---



## 10. System resilience: backup, credential security & recovery

Section 3's backup only covers client invoice files. This section covers backing up **the system itself** — closing the gap where Section 6 named "single point of failure" as a risk but didn't give you a way out of it.

**Backup the pipeline, not just the data:**

- [ ] After every meaningful change, export the n8n workflow as JSON and push it to a private GitHub repo (free). This is your real insurance — if the Oracle VM is lost, the pipeline logic isn't.
- [ ] Keep the Groq prompt/JSON schema (Section 8) in that same repo, versioned — lets you see exactly what changed if accuracy suddenly drops after an edit.
- [ ] Client mapping table and Ops tracker don't need separate backup — Google Sheets keeps its own version history automatically.

**Credential security (non-negotiable once you're handling client financial data):**

- [ ] Store every API key (Groq, Google, Telegram) inside n8n's built-in credential store — never hardcoded in a node or a plain text file.
- [ ] Access the Oracle VM by SSH key only, not password login — a 5-minute setting during VM creation.
- [ ] Never commit an actual API key to GitHub — only the workflow JSON structure, which doesn't include live credentials by default.

**Disaster recovery — the actual steps if the VM goes down:**

1. Spin up a new Oracle Free Tier VM (or just restart the existing one — most outages are transient)
2. Reinstall Docker + n8n
3. Import the latest workflow JSON from GitHub
4. Re-enter credentials into n8n's credential store (deliberately not included in the JSON export)
5. Confirm the email trigger and Telegram bot reconnect

If you've kept up the GitHub backups above, this is under an hour of work. Without them, you're rebuilding from memory — that's the actual risk, not the outage itself.

**Safe testing (protect live clients from your own changes):**

- [ ] Keep one "test client" row in the mapping table pointing to a dummy Sheet/Drive folder. Test every pipeline change against this first — never edit live workflow logic against a real client's Sheet.
- [ ] Only push a change to the live VM after it passes on the test client.

**Rollback (different from disaster recovery — this is for when the system runs fine but a change made it worse):**

- [ ] If a prompt or workflow edit causes accuracy to drop (visible via Section 5's Tab 5 per-field tracking), revert to the last known-good version from GitHub history immediately — don't try to debug forward under live-client pressure. Revert first, diagnose after, on the test client.

---



## 11. Client support & offboarding

**Support channel — make this explicit at onboarding, not implicit:**

- Pick one channel (WhatsApp or Telegram, not both) for clients to reach you with issues. State a plain, honest response expectation (e.g. "same day on working days") — under-promising here protects the relationship more than a fast pipeline does.

**Vernacular / handwritten invoices — set this expectation upfront, don't let it surprise the client:**

- Locally, some vendors send invoices in Telugu/Hindi-mixed text or handwritten format. Tesseract and Groq will perform worse on these than clean printed English invoices. This isn't a pipeline bug to chase — it's exactly why the human confirmation step exists. Telling the client this upfront means a low-confidence flag reads as "the system is working as designed," not "the system is broken."

**Offboarding — if a client pauses or leaves:**

- Their Sheet and Drive folder stay theirs, untouched. Just mark them "inactive" in the Ops tracker's client registry so the pipeline stops processing new invoices from that sender.

---



## 12. Data privacy & access control

Client Sheets and Drive folders hold real financial data — GST numbers, vendor names, amounts. This is a different concern from Section 10's credential security: that protects your API keys, this protects the client's actual data from being seen by the wrong people.

- [ ] Share each client's Sheet with their specific email only (view or comment access) — never "anyone with the link." Link-sharing is the most common accidental data leak in setups like this.
- [ ] Have the automation write via a Google service account, kept separate from your personal Google login — if one set of credentials ever leaks, the damage is contained.
- [ ] Apply the same "specific people only" rule to client Drive backup folders.
- [ ] Define a simple retention rule: keep client data only while they're active; delete Sheet/Drive contents within a set window (e.g. 30 days) of an offboarding request, per Section 11.

**India-specific note — flagging, not legal advice:** vendor names and transaction amounts you're processing could fall under India's Digital Personal Data Protection Act (DPDP), 2023. At pilot scale, with a handful of clients who know exactly what you're doing with their invoices, plain good practice (above) covers you reasonably. If you scale past a few clients, it's worth a short conversation with someone who actually knows Indian data law — genuinely outside what a technical roadmap can responsibly cover.

---



## 13. Operating expectations: latency & incident communication

**Turnaround time — decide this number and state it, don't leave it vague:**

- Realistic pipeline latency: email polling interval (e.g. every 5 min in n8n) plus a few seconds for OCR/Groq processing — an invoice should land in the Sheet within roughly 5-15 minutes of being sent. State this at onboarding so nobody's refreshing the Sheet wondering if it's broken.

**When something breaks — have a one-line response ready, don't improvise under pressure:**

- e.g. "Processing is delayed on my end, looking into it, will update you within [X hours]." Honest, short, no over-explaining the technical cause unless asked. A client hearing from you before they have to ask turns an outage into a minor blip instead of a trust problem.

- [ ] Decide and state your turnaround-time expectation at onboarding
- [ ] Keep a saved incident message template ready before you need it

---



## 14. Documentation & continuity

Right now this system exists only in your head and this roadmap. One small habit closes that:

- [x] Keep a short `README.md` alongside the GitHub-backed workflow JSON (Section 10) — plain language: what each n8n node does, where credentials live, how to onboard/offboard a client, what to check first when something breaks. Half a page is enough. This matters less for "what if you disappear" and more for practical reality — you will forget exact steps after a few months away from a piece of this, and it saves future-you real time.

---



## 15. Handoff note for coding agent (e.g. Claude Code)

When implementing, build in this order: (1) client mapping + identify-client logic, (2) raw backup, (3) extraction (Paddle/n8n build in), (4) Groq structuring with strict JSON schema, (5) Sheet write, (6) Telegram batch summary, (7) failure logging/alerts. Each step should be testable independently before chaining. Keep the Groq prompt and JSON schema in a separate config file so it can be tuned without touching pipeline logic.