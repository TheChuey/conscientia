import { request } from "../squads/api"

const TOOL_DATA = "application/x-conscientia-tool"
const SHOWN_ARGS = ["path", "url", "urls", "query", "search_term", "question"] // what best tells a tool call apart

/**
 * @returns {Promise<{name: string, description: string, asks: boolean}[]>} - asks: the user is asked before each use
 */
export const fetchTools = () => request("/chat-agents/tools").then(({tools}) => tools)

export const dragTool = (event, name) => {
    event.dataTransfer.setData(TOOL_DATA, name)
    event.dataTransfer.effectAllowed = "copy"
}

// while something is dragged over, a browser only tells its type
export const hasTool = (event) => event.dataTransfer.types.includes(TOOL_DATA)
export const draggedTool = (event) => event.dataTransfer.getData(TOOL_DATA)

export const addTool = (agent, name) => agent.tools.includes(name) ? agent : {...agent, tools: [...agent.tools, name]}

/**
 * one line about a tool call, such as "read_file on report.txt", as in conscientia_client.py
 */
export function describeCall({tool, args, error}){
    const given = args || {}
    const first = String([...SHOWN_ARGS.map(name => given[name]), ...Object.values(given)].find(Boolean) ?? "").split(/\s+/).join(" ").trim()
    const text = first ? `${tool} on ${first.slice(0, 60)}${first.length > 60 ? "..." : ""}` : tool
    return error ? `${text} (failed)` : text
}
