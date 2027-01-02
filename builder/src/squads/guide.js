/**
 * What goes into a box, what it does and what comes out, in plain words.
 *
 * Conscientia names each kind of data with one word, such as "url". Here each kind has a name to read and an example.
 */
const DATA = {
    request: {label: "your request", example: "How long do solar panels last?"},
    task: {label: "the Lead's task", example: "Find out how long solar panels last."},
    query: {label: "a question", example: "How long do solar panels last?"},
    queries: {label: "search questions", example: "solar panel lifespan\nsolar panel cost"},
    url: {label: "web addresses", example: "https://example.com/solar-panels"},
    pdf_url: {label: "a PDF address", example: "https://example.com/solar-guide.pdf"},
    file_path: {label: "file paths", example: "reports/solar-panels.txt"},
    document_id: {label: "knowledge documents", example: "solar-guide.md"},
    text: {label: "text", example: "Most solar panels last 25 to 30 years."},
    passages: {label: "exact passages", example: "\"Most panels last 25 to 30 years.\"\nfrom https://example.com/solar-panels"},
    pick_line: {label: "picked passages", example: "PICK 2 b"},
    verified_quote: {label: "checked quotes", example: "\"Most panels last 25 to 30 years.\"\nfound word for word in passage 2 b"},
    issues: {label: "a list of problems", example: "Line 12: the file is never closed"},
    label: {label: "pass or fail", example: "PASS"},
    note: {label: "a line for a log", example: "Checked 3 sources on solar panels"},
    contract: {label: "the boxes on both sides", example: "Web Searcher gives web addresses, Page Reader takes web addresses"}
}
DATA.urls = DATA.url

/**
 * the name and an example of a kind of data. A kind that is new to the builder keeps the word Conscientia has for it.
 */
export const dataOf = (kind) => DATA[kind] || {label: (kind || "data").replace(/_/g, " "), example: ""}

export const dataLabel = (kind) => dataOf(kind).label

// What each part and step does, and its data where the kind alone would say too little
const MEMBERS = {
    "code-reviewer": {does: "Checks one Python file and lists its problems"},
    "command-runner": {does: "Runs one of the commands on a skill's list", takes: {label: "a list of commands", example: "pytest\nruff check"}},
    "file-finder": {does: "Finds the files in a folder that match the task", takes: {label: "a folder and the Lead's task", example: "Find the notes on solar panels."}},
    "file-reader": {does: "Reads a file and copies out what answers the question"},
    "knowledge-doc-reader": {does: "Reads a knowledge document and copies out what answers the question"},
    "knowledge-searcher": {does: "Searches your knowledge base and picks the documents that fit"},
    "link-collector": {does: "Reads the links on a web page and picks the useful ones"},
    "page-reader": {does: "Reads a web page and copies out what answers the question"},
    "pdf-reader": {does: "Reads a PDF and copies out what answers the question"},
    "url-picker": {does: "Checks a list of web pages and picks the ones worth reading"},
    "web-searcher": {does: "Searches the web and picks the results that fit"},

    "questionnaire": {does: "Asks you questions in a pop-up", takes: {label: "the Lead's questions", example: "Which country is it for?"}, 
                        gives: {label: "your answers", example: "Q: Which country is it for?\nA: Spain"}},
    "rag-retriever": {does: "Searches your knowledge base", takes: {label: "the Lead's question", example: "How long do solar panels last?"}, 
                        gives: {label: "matching passages", example: "Most panels last 25 to 30 years. (solar-guide.md)"}},
    "save-file": {does: "Saves the last result as a file", takes: {label: "the last result", example: "Most solar panels last 25 to 30 years."}, 
                    gives: {label: "a saved .txt file", example: "squad_reports/solar-panels.txt"}},
    "execute-search-queries": {does: "Searches the web, once for each line"},
    "fetch-and-parse-url": {does: "Downloads web pages and saves their text"},
    "parse-pdf-document": {does: "Cuts a PDF into passages with page numbers"},
    "chunk-passages": {does: "Cuts long text into numbered passages"},
    "create-file": {does: "Writes the text to a new file, word for word"},
    "read-and-inspect-file": {does: "Reads a file, some of its lines, or only its size"},
    "read-document": {does: "Reads every document in its folder, in full"},
    "append-log-entry": {does: "Adds one dated line to a log file"},
    "archive-delete-file": {does: "Archives files, and deletes scratch files"},
    "knowledge-index": {does: "Adds passages to your knowledge base"},
    "contract-validator": {does: "Stops the run when the boxes on both sides don't fit"},
    "check-evidence": {does: "Checks that every quote is in the source, word for word"},
    "assemble-deliverable": {does: "Builds the report from the checked quotes, with sources"}
}

/**
 * @param {{id: string, description: string, takes?: object, gives?: object}} member - takes and gives are Conscientia's contracts
 * @returns {{does: string, takes: {label: string, example: string}, gives: {label: string, example: string}}}
 */
export function guideOf({id, description, takes, gives}){
    const own = MEMBERS[id] || {}
    return {
        does: own.does || description || "",
        takes: own.takes || (takes ? dataOf(takes.kind) : {label: "task and last result", example: "Sum up what the pages say about solar panels."}),
        gives: own.gives || dataOf(gives?.kind || "text")
    }
}

// The Lead can't answer from these alone: they only point at the content
const ADDRESSES = ["url", "urls", "pdf_url", "document_id", "file_path"]

const sameKind = (one, other) => one && other && one.kind.replace(/^urls$/, "url") === other.kind.replace(/^urls$/, "url")

/**
 * @returns {string[]} - the names of the boxes that give what a member takes, or take what it gives
 */
export function partnersOf(member, side, items){
    if (MEMBERS[member.id]?.[side]) return [] // it works from the task, not from another box
    const other = side === "takes" ? "gives" : "takes"
    const ends = side === "takes" ? (member.takes?.kind === "query" ? ["START"] : []) 
                                    : member.gives && !ADDRESSES.includes(member.gives.kind) ? ["FINISH"] : []
    return [...ends, ...items.filter(item => item.id !== member.id && !MEMBERS[item.id]?.[other] && sameKind(member[side], item[other])).map(({name}) => name)]
}
