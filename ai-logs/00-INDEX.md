# GUTbasket — AI session archive

This index was assembled after development to organize supplied conversation copies and research outputs. It is a retrospective navigation aid, not an original session transcript.

## AI research and development workflow

- **Gemini Deep Research:** Research based on developer-provided instructions and prompts, covering architecture, optimization, model selection, SQLite indexing and implementation trade-offs. Tool attribution is based on the developer's confirmation.
- **Antigravity:** Implementation, debugging, testing and benchmark execution, as recorded in the supplied development conversations.
- **Developer:** Defined requirements, directed AI tools, reviewed recommendations and verified implementation results.

| File | AI tool | Contents and provenance |
|---|---|---|
| [Part B development](part-b-development.md) | Antigravity | Supplied conversation copy: planning, implementation, quota debugging, dataset freeze, scoring, safety fixes and verification. |
| [Part C development](part-c-development.md) | Antigravity | Supplied conversation copy: support CLI, SQLite indexes, benchmarks, tests and documentation. |
| [Part B architecture](research/part-b-architecture.md) | Gemini Deep Research | Research output: provider selection, routing, retrieval and evaluation design; not a complete transcript. |
| [Part C design](research/part-c-design.pdf) | Gemini Deep Research | Research output: synthetic data, indexing, triage and reply design; not a complete transcript. |

## Review highlights

- Part B: provider quotas and retry handling; model parity; frozen evaluation; purchase routing and medical safety; distinction between author and AI-assisted scores.
- Part C: timestamp separator boundary, partial and composite indexes, simulated replies and scaling measurements.
- The development conversation reports 65 passing tests; these results have not been independently rerun for this archive.

## Archive integrity and submission notes

- Original research outputs are preserved unchanged. Development conversation copies and `.jsonl` exports retain their original content except for redaction of personal local directory paths (`<HOME>`) and personal email addresses (`<REDACTED_EMAIL>`).
- Separate Claude planning/review and ChatGPT scoring transcripts are not included in this package. The Gemini research reports should not be cited as evidence of those separate conversations. If those transcripts cannot be added, describe the relevant decisions and scoring provenance accurately in README.md and AI_NOTES.md without pointing to nonexistent transcript evidence.
- Merge this directory into the repository's existing `ai-logs/` directory. Preserve both existing raw `.jsonl` exports. This package does not contain or replace those exports.
- Link this index from README.md. Review all logs for secrets and private information before publishing.
