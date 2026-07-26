# Invoice Automation Agent — Build Roadmap

**Goal:** A zero-cost, client-agnostic invoice extraction system. Client sends an invoice (photo/PDF) via email or WhatsApp → system extracts clean structured data → writes to their Google Sheet → sends a batch confirmation → tracks everything for monitoring. Built once, plug-and-play for any new client.

---

## 1. Tech stack (all free tier)

| Component | Tool | Why |
|---|---|---|
| Orchestration | n8n (self-hosted, Docker) | Free, visual, flexible workflow engine |
| Hosting | Oracle Cloud Free Tier VM | Genuinely free forever, always-on (needed for live triggers) |
| Text extraction (image) | Tesseract OCR | Free, decent accuracy on printed invoices |
| Text extraction (PDF, text-based) | PyMuPDF / pdfplumber | Free, more accurate than OCR when PDF has real text layer |
| Structuring / JSON extraction | Groq API (free tier) | Fast, free LLM inference |
| Storage / client-facing output | Google Sheets (one per client) | Zero learning curve for client, free |
| Raw file backup | Google Drive folder (per client) | Free, keeps originals for verification |
| Client notification | Telegram Bot API | Free, simple, reliable delivery |
| Client mapping / config | Google Sheet or n8n static data | Maps sender email/number → client name → Sheet ID |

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
Extract text (Tesseract for images / PyMuPDF for text-PDFs)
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
- [ ] Install Docker, run n8n locally
- [ ] Create Groq API key
- [ ] Build client mapping sheet (email/number → name → Sheet ID → Drive folder ID)
- [ ] Set up email trigger node in n8n (IMAP or Gmail node)
- [ ] Add "identify client" step (lookup sender against mapping table; unknown sender → alert you, don't process)
- [ ] Add raw file backup step (save original to Drive before any processing)
- [ ] Add extraction step:
  - If PDF with text layer → PyMuPDF
  - If image or scanned PDF → Tesseract
- [ ] Add Groq structuring step — prompt should output strict JSON: `{invoice_number, date, vendor, amount, gst_number, tax_breakdown, confidence_notes}`
- [ ] Write to Google Sheet (append row, status = Pending)
- [ ] Test on 10-15 real/sample invoices (mix of clean and messy) — track accuracy manually

### Phase 2 — Confirmation & monitoring
- [ ] Build Telegram bot (BotFather, free)
- [ ] Add daily batch summary trigger (e.g. 6 PM cron in n8n) — sends count + total + link to Sheet
- [ ] Add exception flagging — if Groq confidence is low or fields missing, flag that row specifically for review instead of batch-approving
- [ ] Add failure alerting — any pipeline step fails → Telegram alert to you (not the client)
- [ ] Review n8n's built-in execution log weekly — track success/fail rate

### Phase 3 — Deploy for live demo/client
- [ ] Set up Oracle Cloud Free Tier VM
- [ ] Deploy n8n via Docker on the VM (so it's always-on, not dependent on your laptop)
- [ ] Point email trigger to a dedicated business inbox (e.g. invoices@yourbusiness.com)
- [ ] Add new client = add one row to mapping table + create their Sheet/Drive folder (this is the "plug and play" part)
- [ ] Record 60-second demo video: invoice in → clean data out

### Phase 4 — Hardening (once you have 1-2 real clients)
- [ ] Add duplicate detection (same invoice sent twice shouldn't create two rows)
- [ ] Add basic validation (GST number format check, date format check) before writing to Sheet
- [ ] Build simple accuracy tracker (log AI output vs. human-corrected value) to generate your "X% accurate" proof point for sales

---

## 4. Client onboarding checklist (repeatable, plug-and-play)

1. Add client's sender email/WhatsApp number to mapping table
2. Create their Google Sheet from a template (copy master template, rename)
3. Create their Drive backup folder
4. Send them the fixed inbox address / WhatsApp number to send invoices to
5. Add them to the Telegram bot's client list for batch summaries
6. Test with 2-3 real invoices before going live

---

## 5. Groq prompt starting point (structuring step)

Use a strict system prompt that forces JSON-only output, defines every field explicitly, and instructs the model to flag uncertainty rather than guess (e.g. include a `confidence_notes` field per invoice, and leave a field `null` if unclear instead of inventing a value). Test this prompt against your messiest sample invoices first, not your cleanest ones — that's where it'll break.

---

## 6. What NOT to build yet
- No custom database (Sheets is enough until a client outgrows it)
- No React dashboard / web UI (Sheets + Telegram is the MVP interface)
- No TDS/Form 16/tax-document processing (higher legal risk, save for later)
- No WhatsApp Business API (paid, complex) — start with email only, add WhatsApp once you have paying clients who need it

---

## 7. Handoff note for coding agent (e.g. Claude Code)
When implementing, build in this order: (1) client mapping + identify-client logic, (2) raw backup, (3) extraction (Tesseract/PyMuPDF), (4) Groq structuring with strict JSON schema, (5) Sheet write, (6) Telegram batch summary, (7) failure logging/alerts. Each step should be testable independently before chaining. Keep the Groq prompt and JSON schema in a separate config file so it can be tuned without touching pipeline logic.
