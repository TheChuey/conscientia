import createPartWidget from "./partWidget"

// The dev server forwards /conscientia to the Conscientia server (see webpack.config.js)
const PARTS_URL = "/conscientia/api/agent-diagnostics/parts"

const INPUT_FIELDS = {
    file_path: {path: "File"},
    url: {url: "Web page address"},
    pdf_url: {pdf_url: "PDF address"},
    query: {}, // the question is the query
    document_id: {document_id: "Document"},
}

/**
 * @returns {object | null} - the fields the part reads mapped to their labels, null if a window can't supply them
 */
function getInputs(part){
    const fields = INPUT_FIELDS[part.input_contract.kind]
    if (!fields) return null

    const inputs = {...fields}
    if (part.id === "file-finder") inputs.path = "Folder"
    if (part.tools.some(tool => tool.includes("knowledge_branch"))) inputs.branch = "Knowledge branch"

    return inputs
}

export async function fetchConscientiaParts(){
    const response = await fetch(PARTS_URL)
    if (!response.ok) throw new Error(`Conscientia answered ${response.status}`)

    const {parts} = await response.json()

    return parts.map(part => {
        const inputs = getInputs(part)
        return {
            id: part.id,
            name: part.name,
            description: part.description,
            category: part.category,
            takes: part.input_contract.kind,
            gives: part.output_contract.kind,
            widgetClass: inputs && createPartWidget(part, inputs)
        }
    })
}
