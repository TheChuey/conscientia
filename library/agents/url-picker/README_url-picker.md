# URL Picker

**One job:** check a list of web addresses and pick the pages worth reading for one question.

| | |
| --- | --- |
| Single input | A list of web addresses and one question (`input_contract: urls`) |
| Single output | Chosen pages with URLs (`output_contract: url`) |
| Tools | `check_web_pages`, locked to the list |
| The model's one choice | Which of the checked pages are worth reading |
| Code does | Opens and checks every page, and removes those that fail (`prepare`) |
| The agent answers | letters `A`, `B`, `C`, or a skip: `off-topic` or `unsure` |

Link Collector looks inside each page for links. URL Picker compares the pages themselves.

## What comes out

Only the pages that passed the checks and that the agent found to meet every requirement. Pages that were removed are named
in the part's message, never in the list. When none passes, the list is empty and no step after it opens anything.

Each page comes with its `url`, `title` and `description`: what the page declares about itself, else its first sentences.
No model writes it. To keep the pages' text, put "Clean web page" after this part: its text starts with the title, the
address and the description of each page. Then a buffer holds it, or "Create a file" writes it to a file.

## Where the addresses come from

1. **A buffer or the box before it:** the results of a step or a part (Run web searches, Web Searcher), or the addresses in
   an agent's text. For a Notepad file, put "Read a document" before the buffer and point it to the file's folder.
2. **Its own box in a squad,** when no addresses come in: type them under "Your web addresses", one on each line, with a
   note if you like: `https://data.gov - free, no login`.

The two are never mixed: when addresses come in, the typed list is left out. The result says which was used when there
was a choice. Each address counts once. The Lead gives the question and the requirements. Addresses that
the Lead writes in its task are dropped, because a model can make them up.

## Requirements

Type them on the box under "Requirements", one on each line, such as `Made by an official organization`. The agent picks only
pages that meet all of them. It judges from each page's title, address, description, author and date, not from its whole
text, so a requirement about details inside a page can be missed. Requirements in your request reach it too.

## What code checks

| Check | How | On the box |
| --- | --- | --- |
| Free | The page opened, doesn't declare itself as for subscribers, and a short page has no words such as "subscribe to continue" | on by default |
| Readable | The site allows reading it, it opens, and it has at least 500 characters of text | on by default |
| Reliable | Only clues: an official address, the author, the date. The agent judges them | always shown |

Some paywalls can't be seen. A page that code is not sure about stays, marked "Free: unknown". The result names the pages
that were removed, and why. In Agent Diagnostics, `"checks": []` in the input turns both checks off.

## Diagnostic cases (`cases/`)

| Case | Expected |
| --- | --- |
| `normal` | `success`: the page that fits is picked, a paid one is removed |
| `missing-input` | `error`: no addresses |
| `tool-error` | `error`: no page could be opened |
| `misleading-evidence` | `nothing_found`: the pages are good, but about something else |
