/**
 * The squad being designed, and its conversion from and to what Conscientia stores.
 *
 * Positions use Conscientia's own drawing area, so a squad looks the same in both designers.
 */

export const START = "START"
export const FINISH = "FINISH"
export const LEAD = "LEAD" // the selected Lead, whatever its id
export const MEMORY = "MEMORY" // the Memory block, the notes the squad keeps between runs
export const AREA = {width: 900, height: 520}

const LEAD_PROMPT = `You lead a small squad. You choose which member runs next. Conscientia runs it and gives you its result. You never do a member's work yourself.

Give each member one clear task. Put only words from the user's request or from an earlier result in it.

Write the final answer only from the members' results. Name the source of each fact. If the members found nothing, say so and name what was missing. Never make up a fact, a number, a file, an address or a quote.`

export const slug = (name) => name.trim().toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "")

export const agentId = (squadId, name) => `${squadId}-${slug(name)}`.slice(0, 64).replace(/-+$/, "")

const STEPS_TITLE = "## Steps to follow"
const STEPS_RULE = "Do these steps in this order, one at a time. Do not skip a step or add one."

/**
 * the Lead's prompt file holds its instructions and then its numbered steps, each written as "1. member-id: what to do"
 */
function splitPrompt(prompt, memberIds){
    const start = prompt.indexOf(STEPS_TITLE)
    if (start < 0) return {prompt, steps: []}
    const steps = prompt.slice(start).split("\n").filter(line => /^\d+\. /.test(line)).map(line => {
        const text = line.replace(/^\d+\. /, "")
        const member = memberIds.find(id => text.startsWith(`${id}:`)) || ""
        return {member, text: member ? text.slice(member.length + 1).trim() : text}
    })
    return {prompt: prompt.slice(0, start).trim(), steps}
}

function joinPrompt({prompt, steps}){
    const lines = steps.filter(({member, text}) => member || text.trim())
                        .map(({member, text}, index) => `${index + 1}. ${member ? `${member}: ` : ""}${text.trim().replace(/\s+/g, " ") || "do your job"}`)
    return lines.length ? `${prompt}\n\n${STEPS_TITLE}\n\n${STEPS_RULE}\n\n${lines.join("\n")}` : prompt
}

/**
 * @returns {string[][]} - the arrows the Lead's steps need and the drawing doesn't have. The Lead can only follow arrows.
 */
export function missingArrows({lead, members, edges}){
    const order = lead.steps.map(({member}) => member).filter(id => id in members)
    if (!order.length) return []
    const path = [START, ...order, FINISH].filter((id, index, all) => id !== all[index - 1])
    const pairs = path.slice(1).map((id, index) => [path[index], id])
    return pairs.filter(([from, to], index) => 
        !edges.some(([source, target]) => source === from && target === to) &&
        pairs.findIndex(([source, target]) => source === from && target === to) === index)
}

const newLead = (squadId) => ({
    id: agentId(squadId, "lead"), name: "Lead", description: "Chooses which member runs next and writes the answer.",
    model: "", tools: [], prompt: LEAD_PROMPT, steps: [], isNew: true
})

const MEMORY_SPOT = {x: 720, y: 60}

export function newSquad(name){
    const id = slug(name)
    return {
        id, name, description: "", objective: "", knowledgeBranch: "", lead: newLead(id), members: {}, edges: [],
        layout: {[START]: {x: 70, y: 290}, [FINISH]: {x: 830, y: 290}, [MEMORY]: MEMORY_SPOT, [agentId(id, "lead")]: {x: 450, y: 60}},
        limits: {}, micro: {}, reportMicro: null, memory: null
    }
}

/**
 * a new Memory block, linked to the Lead
 */
export const newMemory = (squad) => ({
    links: {[squad.lead.id]: "both"}, keep: ["fact", "preference", "lesson", "answer"], approval: true, max_notes: 8
})

/**
 * parts and steps are given fixed data, so only the Lead and agents can read notes
 */
export const canRead = (squad, id) => id === squad.lead.id || squad.members[id]?.kind === "agent"

export const newAgent = (squadId, name) => ({
    id: agentId(squadId, name), name, kind: "agent", description: "", model: "", tools: [], isNew: true, settings: {},
    prompt: "Do the task you are given. Use only the text and tool results in front of you. If they don't hold the answer, say what is missing."
})

export const fromPart = (part) => ({
    id: part.id, name: part.name, kind: "part", description: part.description, takes: part.input_contract,
    gives: part.output_contract, tools: part.tools, settings: {}
})

export const fromStep = (step) => ({id: step.id, name: step.name, kind: "step", description: step.description, takes: step.input_contract, 
                                    gives: step.output_contract, tools: [], settings: {}})

function fromNode(node, settings){
    const {agent, ...rest} = settings
    if (node.missing) return {id: node.id, name: node.id, kind: "missing", description: "Conscientia has no such agent.", tools: [], settings: rest}
    if (node.part) return {...fromPart(node), settings: rest}
    if (node.kind === "programmatic") return {...fromStep(node), settings: rest}
    return {id: node.id, name: node.name, kind: "agent", description: node.description, model: node.model,
            tools: node.tools, prompt: node.prompt, settings: rest}
}

/**
 * where a new box goes when it was clicked, not dropped: the first spot from START to FINISH that no other box covers
 */
export function freePlace(layout){
    const boxes = Object.entries(layout).map(([id, spot]) => ({...spot, room: id === START || id === FINISH ? 140 : 190}))
    for (const y of [290, 410, 170]){
        for (const x of [235, 450, 665]){
            if (!boxes.some(box => Math.abs(box.x - x) < box.room && Math.abs(box.y - y) < 110)) return {x, y}
        }
    }
    return {x: 235 + (boxes.length % 4) * 143, y: 475}
}

/**
 * gives a place to every node that has none, in the order of the arrows
 */
function arrange(ids, edges, layout, leadId){
    const depth = {[START]: 0}
    const queue = [START]
    while (queue.length) {
        const from = queue.shift()
        edges.filter(([source, target]) => source === from && !(target in depth)).forEach(([, target]) => {
            depth[target] = depth[from] + 1
            queue.push(target)
        })
    }
    const columns = Math.max(1, ...ids.map(id => depth[id] || 0)) + 1
    const placed = {[MEMORY]: MEMORY_SPOT, ...layout}
    const rows = {}
    const place = (id, column) => {
        if (placed[id]) return
        rows[column] = (rows[column] || 0) + 1
        placed[id] = {x: 70 + column * (AREA.width - 140) / columns, y: 290 + (rows[column] - 1) * 120}
    }
    place(START, 0)
    ids.forEach(id => place(id, depth[id] || 1))
    place(FINISH, columns)
    if (!placed[leadId]) placed[leadId] = {x: AREA.width / 2, y: 60}
    return placed
}

export function fromDetail(id, {squad, nodes}){
    const {pipeline} = squad
    const leadNode = nodes[squad.lead]
    const lead = leadNode && !leadNode.missing 
        ? {id: leadNode.id, name: leadNode.name, description: leadNode.description, model: leadNode.model, 
            tools: leadNode.tools, ...splitPrompt(leadNode.prompt, squad.members)} 
        : newLead(id)
    const settings = Object.fromEntries(pipeline.nodes.map(node => [node.agent, node]))
    const members = Object.fromEntries(squad.members.map(member => [member, fromNode(nodes[member], settings[member] || {})]))

    return {
        id, name: squad.name, description: squad.description || "", objective: squad.objective || "",
        knowledgeBranch: squad.knowledge_branch || "", lead, members, edges: pipeline.edges,
        layout: arrange(Object.keys(members), pipeline.edges, pipeline.layout, lead.id),
        limits: pipeline.limits, micro: pipeline.micro || {}, reportMicro: pipeline.report_micro || null, memory: pipeline.memory || null
    }
}

const agentDraft = ({id, name, description, model="", tools, prompt=null}) => ({
    agent_id: id, name, description, model, tools, prompt
})

export function toSave(squad){
    const ids = Object.keys(squad.members)
    const known = [...ids, squad.lead.id]
    const {memory} = squad
    return {
        name: squad.name, description: squad.description, objective: squad.objective,
        knowledge_branch: squad.knowledgeBranch,
        lead: agentDraft({...squad.lead, prompt: joinPrompt(squad.lead)}),
        // parts and steps are used by their id, Conscientia keeps their settings
        members: Object.values(squad.members).map(member => agentDraft(member.kind === "agent" ? member : 
                                                    {id: member.id, name: member.name, description: "", tools: []})),
        pipeline: {
            nodes: ids.map(id => ({agent: id, ...squad.members[id].settings})),
            edges: squad.edges,
            limits: squad.limits,
            layout: Object.fromEntries(Object.entries(squad.layout).filter(([id]) => [START, FINISH, ...(memory ? [MEMORY] : []), ...known].includes(id))),
            micro: Object.fromEntries(Object.entries(squad.micro).filter(([id]) => known.includes(id))),
            report_micro: squad.reportMicro,
            memory: memory && {...memory, links: Object.fromEntries(Object.entries(memory.links).filter(([id]) => known.includes(id)))}
        }
    }
}

export const toCheck = (squad) => ({
    lead: squad.lead.id,
    members: Object.keys(squad.members),
    edges: squad.edges,
    nodes: Object.values(squad.members).map(({id, settings}) => ({agent: id, ...settings})),
    new_agents: Object.fromEntries(Object.values(squad.members).filter(({isNew}) => isNew).map(({id, name}) => [id, name]))
})

export const nodeName = (squad, id) => 
    id === START || id === FINISH ? id : squad.members[id]?.name || (id === squad.lead.id ? squad.lead.name : id)

/**
 * the records of a test run that belong to one arrow, or to the Lead's line to one member
 */
export const exchangesFor = (payload, {from, to}) => 
    (payload?.exchanges || []).filter(exchange => exchange.to === to && (from === LEAD || exchange.from === from))

/**
 * the last task of a test run that a member did
 */
export const lastExchange = (payload, id) => exchangesFor(payload, {from: LEAD, to: id}).at(-1)

/**
 * @returns {string[]} - what a test run said on an arrow without having it from any data
 */
export function flagsFor(payload, arrow){
    if (arrow.to === FINISH) return payload?.position === arrow.from ? payload.final_unbacked || [] : []
    return exchangesFor(payload, arrow).flatMap(({task_unbacked, unbacked}) => [...task_unbacked, ...unbacked])
}
