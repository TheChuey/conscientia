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
    "build-references": "Writes the list of sources",
    "check-citations": "Checks each source against what was really found",
    "build-topic-plan": "Topic breakdown in, research plan out",
}

export const hintOf = (id, description) => HINTS[id] || description
