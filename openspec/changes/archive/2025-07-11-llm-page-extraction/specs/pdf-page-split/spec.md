## ADDED Requirements

### Requirement: Split multi-page PDF into single-page files

The system SHALL split a downloaded multi-page PDF into N single-page PDF files in a temporary directory, one file per page, using `pymupdf`.

#### Scenario: Multi-page PDF split

- **WHEN** a PDF with 5 pages is received
- **THEN** the system creates 5 single-page PDF files named `page_001.pdf` through `page_005.pdf` in a temporary directory

#### Scenario: Single-page PDF

- **WHEN** a PDF with 1 page is received
- **THEN** the system creates exactly 1 single-page PDF file named `page_001.pdf` in a temporary directory

### Requirement: Temporary directory lifecycle

The system SHALL create a temporary directory per PDF document for single-page files. The temporary directory SHALL only be deleted after ALL pages have been consumed AND the final .md file has been assembled. Failed single-page PDFs may remain in the temp directory until final cleanup, at which point they are deleted along with the temp directory.

#### Scenario: Temp directory created and cleaned up

- **WHEN** PDF splitting starts
- **THEN** a unique temporary directory is created
- **AND** after all pages have been consumed and the final `.md` has been assembled, the directory and all its contents are deleted

### Requirement: Handle unreadable PDFs gracefully

The system SHALL catch errors during PDF splitting and propagate them as a pipeline failure without crashing the application.

#### Scenario: Corrupted PDF

- **WHEN** the input PDF is corrupted or encrypted
- **THEN** the system logs an error and returns a failure state for the pipeline node
