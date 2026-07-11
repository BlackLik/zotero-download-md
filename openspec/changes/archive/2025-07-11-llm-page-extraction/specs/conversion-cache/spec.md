## ADDED Requirements

### Requirement: Skip LLM conversion when fully cached

The system SHALL check for an existing `.md` and `.meta.json` before starting LLM conversion. If `<pdf_name>.md` exists AND `<pdf_name>.meta.json` records a `page_count` that equals the total number of pages in the current PDF, the entire LLM conversion stage SHALL be skipped.

#### Scenario: Cache hit — fully converted

- **WHEN** the PDF `article.pdf` (15 pages) has an existing `article.md` and `article.meta.json` with `{"page_count": 15}`
- **THEN** the LLM conversion stage is skipped entirely for this PDF

#### Scenario: Cache miss — no markdown file

- **WHEN** the PDF `article.pdf` has no existing `article.md`
- **THEN** the LLM conversion stage proceeds from page 1

#### Scenario: Cache miss — no meta file

- **WHEN** the PDF `article.pdf` has an existing `article.md` but no `article.meta.json`
- **THEN** the LLM conversion stage proceeds from page 1 (meta file missing, cannot verify)

#### Scenario: Cache invalid — page count changed

- **WHEN** the PDF `article.pdf` (15 pages) has an existing `article.md` and `article.meta.json` with `{"page_count": 12}`
- **THEN** the LLM conversion stage proceeds from page 1 (PDF was updated, page count differs)

### Requirement: Incremental cache — resume from last written page

The system SHALL support resuming partial conversions. `<pdf_name>.meta.json` SHALL be written/updated after EACH successful page conversion. The `page_count` field SHALL track how many pages have been successfully written to `<pdf_name>.md`.

On restart, the system SHALL:
- Read `page_count` from `.meta.json` to determine the next unwritten page
- Skip pages 1 through `page_count` (already written)
- Resume conversion from page `page_count + 1`

#### Scenario: Resume after interruption

- **WHEN** the PDF `article.pdf` (15 pages) has `article.md` with 7 pages written and `article.meta.json` records `{"page_count": 7}`
- **THEN** the system skips pages 1–7 and resumes conversion from page 8
- **AND** `.meta.json` is updated to `{"page_count": 8}` after page 8 is written, and so on

#### Scenario: Permanently skipped page is not retried

- **WHEN** `.meta.json` records `skipped_pages: [3, 7]` and `page_count: 10`
- **THEN** pages 3 and 7 are NOT retried on resume; the system continues from the next unprocessed page

#### Scenario: Fully converted — no resume needed

- **WHEN** the PDF `article.pdf` (15 pages) has `article.meta.json` with `{"page_count": 15}`
- **THEN** the system skips the entire LLM conversion stage (equivalent to cache hit)

### Requirement: Metadata written incrementally

The system SHALL write `.meta.json` after each successful page conversion (not only at the end), recording `page_count` (number of pages processed so far), `converted_at` (ISO 8601 timestamp of the most recent page write), and `skipped_pages` (list of page numbers permanently skipped, e.g., due to render failures).

#### Scenario: Metadata updated per page

- **WHEN** page 5 of a 15-page PDF is successfully converted and its Markdown appended to `<pdf_name>.md`
- **THEN** `<pdf_name>.meta.json` is written/updated with `{"page_count": 5, "converted_at": "<iso8601>", "skipped_pages": [3]}` (assuming page 3 was permanently skipped)
