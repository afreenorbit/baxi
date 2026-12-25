# Sarvam AI

| Job | Product | Model | Price used by the limit |
| --- | --- | --- | --- |
| Hears you, detects the language | Speech to text | `saaras:v4` | ₹0.49 a minute |
| Understands, plans, drafts, answers about documents | Chat | `sarvam-105b` | ₹10 in, ₹25 out, per million tokens |
| Splits "learn graphs, buy milk and quiz tomorrow at 10" into separate requests | Chat with tool calling | `sarvam-105b` | The same |
| Friendly talk | Chat | `sarvam-105b-conversations` | The same |
| Speaks | Text to speech | `bulbul:v4-flash` | ₹2 per 1,000 characters |
| Reads photos, PDFs and Word files | Document AI Parse | default | ₹0.50 a page |
| Says Google Calendar's messages in Hindi or Kannada | Translate | default | ₹2 per 1,000 characters |

These are pay-as-you-go prices without GST. Check https://docs.sarvam.ai/api/getting-started/pricing.md before
relying on them. In test runs, one spoken conversation about a task came to roughly ₹0.60 to ₹1.80 by Baxi's own estimate,
mostly for reading long emails aloud. Check your Sarvam dashboard for the real bill.

## Turn it on (spends credits)

**On the laptop:** put `SARVAM_API_KEY=...` in `.env` in the main folder. Run `python check_sarvam.py` to test every
product (about ₹1.30), or `python run_on_laptop.py --real` to use Baxi. Don't copy that `.env` anywhere public.

**On the Pi:** put `SARVAM_API_KEY` and `BAXI_AI=sarvam` in `baxi2.env`, and restart. The laptop page then shows
"Sarvam on" with the estimated spending so far that day.

## Spending limit

Baxi stops calling Sarvam once its estimate for the day reaches `BAXI_DAILY_RUPEES` (20 by default). The
estimate for chat assumes a long answer, so it usually overstates. It is Baxi's own count, not Sarvam's bill.
Short repeated phrases are kept on the Pi and cost nothing the second time.

## How answers are kept safe

- Decisions must follow a fixed JSON shape (`response_format`), and `brain.py` checks them again. Plans and openings are asked
  for as plain lines, which proved faster and steadier.
- With tool calling, Sarvam only names functions from Baxi's own short list. Nothing runs until `Brain.actions` has checked that each name, day
  and time was really said, and calendar events still wait for a clear yes.
- Emails with numbers, days or finished work the person never mentioned are written again, and such sentences are removed.
- Days and times are read by fixed rules first (`dates.py`); the AI's answer is used only when they find nothing.
- A notice's date is used only if it is really on the page, and Baxi reads it aloud first.
- Text in a notice is treated as information, never as orders.
- The AI has no way to send, book or approve anything.

The voices are set in `VOICES` in `pi/baxi/sarvam_ai.py`. Listen first:
https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/voices

## When something goes wrong

Baxi says which problem it is: a wrong key, no credits left, too busy, no internet, a locked file, or today's limit reached.
Tasks are kept. PDFs over 20 pages are sent in parts, up to 60 pages. Silence is never sent.
