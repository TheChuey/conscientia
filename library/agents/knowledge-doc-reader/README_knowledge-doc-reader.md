# Knowledge Doc Reader

**One job:** read one indexed document and return the answering passages.

| | |
| --- | --- |
| Single input | One document path and one question (`input_contract: document_id`) |
| Single output | Exact passages (`output_contract: passages`) |
| Tools | `read_knowledge_branch_document` — locked to the one document |
| The model's one choice | Which document passages answer it |
| Code does | Reads and splits the document (`prepare`); `read_choice` keeps only real passages |
| The agent answers | letters `A`, `B`, `C`, or a skip: `off-topic` or `unsure` |

## Diagnostic cases (`cases/`)

| Case | Expected |
| --- | --- |
| `normal` | `success` — answering passages picked |
| `missing-input` | `error` — no document id |
| `tool-error` | `error` — the document could not be read |
| `misleading-evidence` | `nothing_found` — passages exist but none answers |

Run them in Agent Diagnostics; the part must clear its reliability bar (all cases to their expected
status through `run_part`) before a squad uses it.
