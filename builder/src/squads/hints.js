/**
 * the short line under each name in the left list: what goes in and what comes out.
 * Anything not listed here shows its own description from Conscientia.
 */
const HINTS = {
    "code-reviewer": "Python file in, problems out",
    "command-runner": "Command list in, pass or fail out",
    "file-finder": "Request in, matching files out",
    "file-reader": "File in, exact passages out",
    "knowledge-doc-reader": "Knowledge base document in, exact passages out",
    "knowledge-searcher": "Question in, knowledge base documents out",
    "link-collector": "Web page in, useful links out",
    "page-reader": "Web page in, exact passages out",
    "pdf-reader": "PDF link in, exact passages out",
    "web-searcher": "Question in, web addresses out",

    "questionnaire": "Asks you questions, passes on your answers",
    "rag-retriever": "Question in, knowledge base passages out",
    "save-file": "Saves the last result as a text file",
    "execute-search-queries": "Search strings in, web addresses out",
    "fetch-and-parse-url": "Web addresses in, saved text files out",
    "parse-pdf-document": "PDF in, passages with page numbers out",
    "chunk-passages": "Text in, numbered passages out",
    "create-file": "Text in, new file out",
    "read-and-inspect-file": "File in, its text or size out",
    "append-log-entry": "Adds a dated line to a log",
    "archive-delete-file": "Archives files, deletes scratch files",
    "knowledge-index": "Passages in, knowledge base document out",
    "contract-validator": "Stops the run when two boxes don't fit",
    "check-evidence": "Picks in, quotes checked word for word out",
    "assemble-deliverable": "Checked quotes in, report with sources out",
}

export const hintOf = (id, description) => HINTS[id] || description
