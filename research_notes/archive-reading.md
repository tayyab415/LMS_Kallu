# Reading real documents into the class archive

Internal. 29 Dec 2026. Notes behind the PDF reader in `learning/archive.py` and the public documents the archive evaluation uses.

## Why this was looked at

The first reader used pypdf's plain text extraction. It read the English sample handout letter for letter. A Hindi handout printed from Chrome came back with vowel signs missing, so search, quotes and the tutor would all have worked on wrong words. That started a survey of how real Hindi PDFs give back their text.

## The public documents

Eleven public government PDFs, fetched on 29 Dec 2026. They stand in the evaluation as the other material of a trainer's archive, and they are the test of reading files nobody here made. `evals/archive/documents.json` holds each one's URL, size and SHA-256. The files stay in the ignored `.local/archive-docs/` and are not in this repository. `python -m evals.archive.run --fetch` downloads any that are missing and refuses a file whose hash differs.

| Name | Source | Pages | What it showed |
| --- | --- | --- | --- |
| d1 | [Department of Official Language annual programme 2025-26](https://cag.gov.in/uploads/media/MHA-ANNUAL-PROGRAME-2025-26-1-0683ecb8bb38709-51695944.pdf) | 50 | Made in Word, Hindi and English on facing pages. The file gives the Hindi back scrambled on 26 pages. English reads correctly. |
| d4 | [DoPT office memorandum on induction training, 27 Oct 2025, re-hosted](https://www.staffnews.in/wp-content/uploads/2025/10/Instructions-for-Mandatory-Induction-Training-Programme-of-Multi-Tasking-Staff-of-Central-Secretariat.pdf) | 5 | Reads correctly. |
| d7 | [ICMR circular on training at the Central Translation Bureau](https://www.icmr.gov.in/icmrobject/uploads/Circular/1766466727_nominationofhindicadreofficialsfortrainingatcentraltranslationbureauctb.pdf) | 2 | A scan with a poor text layer. Kept as the file gives it. |
| d10 | [Delhi Services Department training papers](https://services.delhi.gov.in/sites/default/files/Services/universal-tab/1_127.pdf) | 32 | Printed e-mails and lists. Reads correctly. |
| d11 | [Audit office order on iGOT courses](https://cag.gov.in/uploads/ae_circulars_office_orders/CircularsOfficeOrders-069cd0cd547b2e2-94002493.pdf) | 10 | A scan. Two pages have no text at all. |
| d13 | [MoHUA note on Mission Karmayogi](https://mohua.gov.in/static/uploads/2026/06/57fd6e79eca51c5e4e1cc9780f2a5ac4.pdf) | 8 | One page has no text. |
| d14 | [PIB backgrounder on Karmayogi Saptah, Oct 2024](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2024/oct/doc20241027424701.pdf) | 5 | Reads correctly. |
| d15 | [Survey of India circular carrying a DoPT iGOT memorandum](https://www.surveyofindia.gov.in/documents/circulars/document-69303-OM-19-01-2024.pdf) | 23 | A scan with a usable text layer. |
| d17 | [DoPT memorandum T-28/27/2025-iGOT, re-hosted](https://www.staffnews.in/wp-content/uploads/2025/08/CORRIG_19.08.2025_APAR-iGOT.pdf) | 5 | Reads correctly. |
| d18 | [Delhi Services Department training circular](https://services.delhi.gov.in/sites/default/files/Services/universal-tab/draft_2_0.pdf) | 2 | Reads correctly. |
| d19 | [Accountant General (Audit-II) Odisha circular on iGOT](https://cag.gov.in/uploads/ae_circulars_office_orders/CircularsOfficeOrders-062d65860b74da1-57869197.pdf) | 10 | Hindi set in Kruti Dev on 6 pages. The file's text for those pages is Latin letters that only look like Hindi in that font. |

Thirteen files were downloaded and eleven kept. Several other downloads failed on certificate errors or returned web pages. Certificate checks were not switched off.

Usage: these are public documents of Indian government bodies, used here only to test reading and search. Nothing from them is redistributed.

## What goes wrong with Hindi in a PDF, and what the reader does

**1. The file notes the real text beside the glyphs, and plain extraction ignores the note.** Chrome writes each Hindi cluster as glyphs wrapped in a span that carries the Unicode text (`/Span <</ActualText …>> BDC … EMC`). pypdf 7.2.0 reads the glyphs and skips the note, which loses vowel signs. Three readers were compared on the same Chrome-printed Hindi page:

| Reader | Result |
| --- | --- |
| pypdf, plain | Vowel signs and conjuncts missing. |
| poppler `pdftotext` | Close, with stray spaces inside some Hindi words. |
| PDFium (`pypdfium2`) | Extra spaces inside words and some syllables twice. |
| pypdf, with the noted text put in place of the glyphs | Exact. |

The reader now rewrites each page's content so a noted span shows its noted text, then lets pypdf extract as usual. Measured on the sample files: 101 of 101 sentences found letter for letter, 18 of them Hindi. If the rewrite fails for any reason the page falls back to plain extraction.

**2. Hindi in a font from before Unicode.** Kruti Dev, DevLys, Chanakya and their kin draw Hindi shapes for Latin key codes. The text in the file is Latin gibberish. The reader recognises these fonts by name and leaves their text out. The item records the pages, and both the trainer and the trainee are told that some text on those pages could not be read. Converting these fonts to Unicode is possible with a mapping table per font. It is not built.

**3. Hindi the file gives back in the wrong order.** Word-made PDFs can carry a to-Unicode table that puts vowel signs before their consonants or splits clusters. The text looks like Hindi and is not readable. The reader measures two things on each page's Hindi words: how many start with a dependent sign or have two vowel signs in a row, and how many are a single letter. Measured rates:

| Text | Broken words | Single-letter words |
| --- | --- | --- |
| 34,948 words of this repository's own Hindi | 0 | 0.21% |
| Scrambled pages of d1 | 1.9% to 19.6% | 4% to 26% |

A page is treated as scrambled at 1% broken words (and at least two), or 8% single-letter words (and at least five). Its Hindi is left out and its English kept. The thresholds come from these two measurements only. A wider set of files could move them.

**4. Scans.** A scan with no text layer is stored and opened but not searched, and says so. A scan with a text layer is read as the file gives it, whatever the quality. Reading scans properly needs OCR, which is not built.

## What this means for the pitch

A claim that Orbit "reads Hindi PDFs" is true for PDFs that carry real Unicode text, which is what a browser or a current office suite writes. It is not true for scans or for legacy-font files, and the product says so on the item instead of showing wrong text. OCR and legacy-font conversion are roadmap items.
