## ADDED Requirements

### Requirement: Render PDF page to PNG image

The system SHALL render each single-page PDF to a PNG image at 150 DPI using `pymupdf` before sending to the LLM.

#### Scenario: Successful render

- **WHEN** a valid single-page PDF is provided
- **THEN** the system produces a PNG image in the temporary directory

#### Scenario: Render failure

- **WHEN** the PDF page cannot be rendered (e.g., corrupt page data)
- **THEN** the system logs an error and skips that page

#### Scenario: Page permanently skipped due to render failure

- **WHEN** a PDF page cannot be rendered (e.g., corrupt page data)
- **THEN** the system logs an error, records the page as permanently skipped in `.meta.json` under a `skipped_pages` list, and increments `page_count` so the page is not retried on restart

### Requirement: Send page image to LLM via OpenAI-compatible API

The system SHALL send the rendered PNG image to an OpenAI-compatible chat completions endpoint with a structured prompt requiring Markdown output.

#### Scenario: Sending page to LLM

- **WHEN** a PNG image of a page is ready
- **THEN** the system sends a request to the OpenAI-compatible API with the image as an `image_url` content block and the prompt from `src/prompts/page_to_md.txt`
- **AND** the prompt requests that the LLM output tables as `| col | col |` format, formulas as LaTeX `$...$` / `$$...$$`, and charts/diagrams as PlantUML (` ```puml ... ``` `) or text description

#### Scenario: LLM returns a response

- **WHEN** the LLM API returns a successful response
- **THEN** the system extracts the Markdown content from the response and stores it for assembly into the final `.md`

### Requirement: Prompt content

The system SHALL send a prompt to the LLM requesting Markdown output with the following minimum content requirements:

- **Output language:** same as the source document (or specify Russian/English as configured)
- **Preserve document structure:** headings, paragraphs, lists
- **Tables SHALL be converted** to Markdown tables (`| col | col |`)
- **Formulas SHALL be converted** to LaTeX (`$inline$`, `$$block$$`)
- **Charts/diagrams SHALL be converted** to PlantUML (` ```puml ... ``` `) OR a text description with key statistics
- **Anti-hallucination guard:** DO NOT invent content not visible on the page
- **Headers/footers/page numbers:** skip or mark as metadata

#### Scenario: Prompt structure requirements

- **WHEN** the prompt is sent to the LLM
- **THEN** it includes instructions to output tables as `| col | col |` format, formulas as LaTeX, and charts/diagrams as PlantUML or text statistics
- **AND** it includes an anti-hallucination clause instructing the model to not invent content

#### Scenario: Prompt language instruction

- **WHEN** the prompt is sent to the LLM
- **THEN** it specifies that output language must match the source document language

### Requirement: Retry on LLM failure

The system SHALL retry failed LLM calls up to 3 times with exponential backoff (using `tenacity`), then skip the page with a warning log if all retries are exhausted.

#### Scenario: Transient API failure

- **WHEN** the LLM API returns a transient error (5xx, timeout)
- **THEN** the system retries up to 3 times and succeeds on a subsequent attempt

#### Scenario: Persistent API failure

- **WHEN** the LLM API fails on all 3 retry attempts
- **THEN** the system logs a warning, skips the page, and continues with the next page

### Requirement: Delete single-page PDF after conversion

The system SHALL delete the single-page PDF file immediately after successful LLM conversion of that page.

#### Scenario: Successful conversion

- **WHEN** the LLM returns valid Markdown for a page
- **THEN** the single-page PDF for that page is deleted from the temporary directory

#### Scenario: Failed conversion — keep file

- **WHEN** the LLM fails to convert a page (all retries exhausted)
- **THEN** the single-page PDF is NOT deleted (preserved for manual review before final temp dir cleanup)

### Requirement: Incrementally write per-page Markdown into final output

The system SHALL append each page's Markdown to the final `.md` file as soon as the page is successfully converted (not collect in memory and write at the end). The `.md` file SHALL be named `<pdf_name>.md` (matching the original PDF filename). Pages SHALL be separated by `<!-- page N -->` markers.

#### Scenario: Incremental write on each successful page

- **WHEN** page 3 of a 5-page PDF is successfully converted
- **THEN** its Markdown is immediately appended to `<pdf_name>.md`, preceded by `<!-- page 3 -->`

#### Scenario: Partial success — crash recovery

- **WHEN** the process is interrupted after 3 of 5 pages have been written
- **THEN** `<pdf_name>.md` contains Markdown for pages 1–3 with `<!-- page N -->` separators
- **AND** on restart, pages 1–3 are skipped and conversion resumes from page 4

### Requirement: Prompt loaded from plain text file

The system SHALL load the LLM prompt from a plain text file located at `src/prompts/page_to_md.txt` using `load_prompt() -> str` (no parameters, no template rendering).

#### Scenario: Prompt loaded

- **WHEN** the LLM conversion node initializes
- **THEN** the prompt is read from `src/prompts/page_to_md.txt` and returned as a string
