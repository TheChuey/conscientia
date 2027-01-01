# Web Searcher

**One job:** search the web for one query and choose which result URLs are worth reading.

| | |
| --- | --- |
| Single input | One search query (`input_contract: query`) |
| Single output | Chosen result URLs with titles (`output_contract: url`) |
| Tools | `internet_Search_URL_finder` |
| The model's one choice | Which numbered results are on-topic |
| The agent answers | letters `A`, `B`, `C`, or a skip: `off-topic` or `unsure` |

Feeds **Page Reader**: its `url` output satisfies Page Reader's `url` input, so a squad can chain
Web Searcher → Page Reader and the Lead loops Page Reader once per chosen URL.

Cases: `normal` (success), `missing-input` and `tool-error` (`error`), `misleading-evidence` (`nothing_found`).
