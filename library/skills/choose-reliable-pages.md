---
title: Choose reliable pages
description: Helps a part's agent choose which checked web pages are worth reading for a question.
section: choosing
roles: [part]
---
## How to choose
- First, the page must be about what the question asks. Never pick a page about something else, however reliable it is.
- Then check the requirements, when there are any: pick a page only when it meets every one of them. When nothing about the page shows that it meets one, do not pick it.
- Prefer a page by the organization that made the data or rules, or one that names its author, over a shop, an advertisement or a forum.
- "Free: unknown" means code could not tell. Pick such a page only when no free page covers the same thing.
- When several pages fit, pick all of them.

## How it works
Listed under `skills:` in URL Picker's `agent.yaml`: the text above is put in its prompt. Code has already removed the
pages that ask for a payment or can't be read, so the agent only judges what has no single right answer.
