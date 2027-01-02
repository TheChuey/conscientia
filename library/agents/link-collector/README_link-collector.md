# Link Collector

**One job:** list the links on one web page and pick the ones that fit the question.

| | |
| --- | --- |
| Single input | One URL and one question (`input_contract: url`) |
| Single output | Chosen links with URLs (`output_contract: url`) |
| Tools | `page_links` — locked to the one URL |
| The model's one choice | Which on-page links fit the question |
| Code does | Fetches the links (`prepare`); `read_choice` keeps only real listed links |
| The agent answers | letters `A`, `B`, `C`, or a skip: `off-topic` or `unsure` |

## Which links the agent sees

1. Links whose text or address shares a word with the question, those with the most words first. The site's own
   name doesn't count: on nodejs.org, "node" is in almost every link.
2. When fewer than 10 links do, the page's other links too, because a link that fits can use different words.

The agent sees each link's text and address, 10 at a time and at most 40 in all. When the page has more, the
result says how many it was shown. When more than 40 links share a word and none was picked, the result is an
`error`, never `nothing_found`.

## Diagnostic cases (`cases/`)

| Case | Expected |
| --- | --- |
| `normal` | `success` — fitting links are picked |
| `missing-input` | `error` — no URL |
| `tool-error` | `error` — the page could not be read |
| `misleading-evidence` | `nothing_found` — links exist but none fits; the agent skips |

Run them in Agent Diagnostics; the part must clear its reliability bar (all cases to their expected
status through `run_part`) before a squad uses it.
