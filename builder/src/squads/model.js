/**
 * The squad being designed, and its conversion from and to what Conscientia stores.
 *
 * Positions use Conscientia's own drawing area, so a squad looks the same in both designers.
 */

export const START = "START"
export const FINISH = "FINISH"
export const LEAD = "LEAD" // the selected Lead, whatever its id
export const AREA = {width: 900, height: 520}

const MODULE_SPOTS = [{x: 720, y: 60}, {x: 180, y: 60}]
export const MAX_MODULES = 21 // one for each member and the Lead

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
export function missingArrows({lead, members, edges, buffers}){
    const order = lead.steps.map(({member}) => member).filter(id => id in members)
    if (!order.length) return []
    const path = [START, ...order, FINISH].filter((id, index, all) => id !== all[index - 1])
    const pairs = path.slice(1).map((id, index) => [path[index], id])
    const drawn = allEdges({edges, buffers})
    return pairs.filter(([from, to], index) => 
        !drawn.some(([source, target]) => source === from && target === to) &&
        pairs.findIndex(([source, target]) => source === from && target === to) === index)
}

const newLead = (squadId) => ({
    id: agentId(squadId, "lead"), name: "Lead", description: "Chooses which member runs next and writes the answer.",
    model: "", tools: [], prompt: LEAD_PROMPT, steps: [], isNew: true
})

export function newSquad(name){
    const id = slug(name)
    return {
        id, name, description: "", objective: "", knowledgeBranch: "", lead: newLead(id), members: {}, edges: [],
        layout: {[START]: {x: 70, y: 290}, [FINISH]: {x: 830, y: 290}, [agentId(id, "lead")]: {x: 450, y: 60}},
        limits: {}, micro: {}, reportMicro: null, memories: [], buffers: []
    }
}

/**
 * a memory module: it holds what the one box it is connected to was given and returned
 */
export const newModule = ({memories}) => ({
    id: `MEMORY-${Date.now().toString(36)}`, name: memories.length ? `Memory ${memories.length + 1}` : "Memory", box: "", group: "", hold: 10
})

export const isModule = (id) => id.startsWith("MEMORY-") // the ids of other boxes have no capitals

export const MAX_BUFFERS = 10
export const BUFFER_LIMIT = 8000

/**
 * a buffer: a box in the arrows. It holds what the boxes in "from" return until the boxes in "to" need it.
 */
export const newBuffer = ({buffers}, from=[], to=[]) => ({
    id: `BUFFER-${Date.now().toString(36)}`, name: buffers.length ? `Buffer ${buffers.length + 1}` : "Buffer", from, to, 
    organize: "item", give: "list", shape: "match", limit: BUFFER_LIMIT
})

export const isBuffer = (id) => id.startsWith("BUFFER-")

/**
 * the arrows that go through a buffer, from each box before it to each box after it. Conscientia keeps them with the others.
 */
export const throughBuffer = ({from, to}) => from.flatMap(source => to.map(target => [source, target]))

const samePair = ([from, to]) => ([source, target]) => source === from && target === to

/**
 * every arrow between two boxes, straight or through a buffer
 */
export const allEdges = ({edges, buffers}) => 
    [...edges, ...buffers.flatMap(throughBuffer).filter(pair => !edges.some(samePair(pair)))]

/**
 * the arrows as they are drawn: to a buffer and on from it
 */
export const bufferArrows = (buffers) => buffers.flatMap(({id, from, to}) => [...from.map(box => [box, id]), ...to.map(box => [id, box])])

/**
 * the checks of the arrows that one drawn arrow stands for
 */
export function checksOf({buffers}, checks, {from, to}){
    const buffer = buffers.find(({id}) => id === from || id === to)
    if (!buffer) return checks.filter(arrow => arrow.from === from && arrow.to === to)
    return checks.filter(arrow => buffer.id === to ? arrow.from === from && buffer.to.includes(arrow.to) 
                                                    : arrow.to === to && buffer.from.includes(arrow.from))
}

/**
 * the buffers without the connections to a box that is gone
 */
export const leaveBuffers = (buffers, box) => 
    buffers.map(({from, to, ...buffer}) => ({...buffer, from: from.filter(id => id !== box), to: to.filter(id => id !== box)}))

/**
 * a place for a buffer: between the boxes it connects when there is room, above or below that, or where any new box goes
 */
export function bufferPlace(layout, {from, to}){
    const middle = (axis) => [...from, ...to].reduce((sum, id) => sum + layout[id][axis], 0) / (from.length + to.length)
    if (!from.length || !to.length) return freePlace(layout)
    const x = middle("x"), y = middle("y")
    return freeSpot([0, 120, -120, 170, -170].map(away => ({x, y: y + away})).filter(({y}) => y > 40 && y < AREA.height - 40), layout) || freePlace(layout)
}

/**
 * the modules that are joined to a module, without itself
 */
export const joinedTo = (memories, {id, group}) => group ? memories.filter(module => module.group === group && module.id !== id) : []

/**
 * joins modules, and with them the ones they were joined to before
 */
export function joinModules(memories, ids){
    const chosen = memories.filter(({id}) => ids.includes(id))
    const groups = chosen.map(({group}) => group).filter(Boolean)
    const group = groups[0] || chosen[0].id
    return memories.map(module => ids.includes(module.id) || groups.includes(module.group) ? {...module, group} : module)
}

/**
 * takes a module out of its group. The others stay joined, unless only one is left.
 */
export function leaveGroup(memories, id){
    const {group} = memories.find(module => module.id === id)
    const alone = memories.filter(module => module.group === group).length < 3
    return memories.map(module => module.id === id || (alone && module.group === group) ? {...module, group: ""} : module)
}

/**
 * what a box does with its memory. An agent and the Lead read text; the work of a part or a step is only held.
 */
export const memoryUse = (squad, id) => 
    ["part", "step"].includes(squad.members[id]?.kind) 
        ? "What goes in and out is held here. This box doesn't read it back, because it always works on fresh data." 
        : "What goes in and out is held here, and this box reads its last result before it works again."

const freeSpot = (spots, layout) => 
    spots.find(spot => !Object.values(layout).some(({x, y}) => Math.abs(x - spot.x) < 190 && Math.abs(y - spot.y) < 95))

/**
 * a place for a new module: beside the Lead when there is room, else where any new box goes
 */
export const modulePlace = (layout) => freeSpot(MODULE_SPOTS, layout) || freePlace(layout)

/**
 * the layout with a module next to the box it is connected to, so that its line crosses no other box. Without room there it stays.
 */
export function besideBox(squad, id, box){
    const {[id]: spot, ...others} = squad.layout
    const {x, y} = others[box]
    const spots = box === squad.lead.id ? MODULE_SPOTS : [{x, y: y - 125}, {x, y: y + 125}]
    return {...others, [id]: freeSpot(spots.filter(({y}) => y > 30), others) || spot}
}

/**
 * the modules without the connection to a box that is gone
 */
export const unlink = (memories, id) => memories.map(module => module.box === id ? {...module, box: ""} : module)

export const newAgent = (squadId, name) => ({
    id: agentId(squadId, name), name, kind: "agent", description: "", model: "", tools: [], isNew: true, settings: {},
    prompt: "Do the task you are given. Use only the text and tool results in front of you. If they don't hold the answer, say what is missing."
})

export const fromPart = (part) => ({
    id: part.id, name: part.name, kind: "part", description: part.description, takes: part.input_contract,
    gives: part.output_contract, tools: part.tools, codeJob: part.code_job, modelChoice: part.model_choice, guides: part.guides, settings: {}
})

export const fromStep = (step) => ({id: step.id, name: step.name, kind: "step", description: step.description, takes: step.input_contract,
                                    gives: step.output_contract, tools: [], contextDefault: step.context_chars ?? 3000, settings: {}})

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
    const placed = {...layout}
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

const placeModules = (memories, layout) => 
    memories.reduce((placed, {id}) => placed[id] ? placed : {...placed, [id]: modulePlace(placed)}, layout)

const placeBuffers = (buffers, layout) => 
    buffers.reduce((placed, buffer) => placed[buffer.id] ? placed : {...placed, [buffer.id]: bufferPlace(placed, buffer)}, layout)

export function fromDetail(id, {squad, nodes}){
    const {pipeline} = squad
    const leadNode = nodes[squad.lead]
    const lead = leadNode && !leadNode.missing 
        ? {id: leadNode.id, name: leadNode.name, description: leadNode.description, model: leadNode.model, 
            tools: leadNode.tools, ...splitPrompt(leadNode.prompt, squad.members)} 
        : newLead(id)
    const settings = Object.fromEntries(pipeline.nodes.map(node => [node.agent, node]))
    const members = Object.fromEntries(squad.members.map(member => [member, fromNode(nodes[member], settings[member] || {})]))

    const {memories=[], buffers=[]} = pipeline
    const buffered = buffers.flatMap(throughBuffer)
    const layout = arrange(Object.keys(members), pipeline.edges, pipeline.layout, lead.id)

    return {
        id, name: squad.name, description: squad.description || "", objective: squad.objective || "",
        knowledgeBranch: squad.knowledge_branch || "", lead, members, 
        edges: pipeline.edges.filter(edge => !buffered.some(samePair(edge))), layout: placeBuffers(buffers, placeModules(memories, layout)),
        limits: pipeline.limits, micro: pipeline.micro || {}, reportMicro: pipeline.report_micro || null, memories, buffers
    }
}

const agentDraft = ({id, name, description, model="", tools, prompt=null}) => ({
    agent_id: id, name, description, model, tools, prompt
})

export function toSave(squad){
    const ids = Object.keys(squad.members)
    const known = [...ids, squad.lead.id]
    const {memories, buffers} = squad
    return {
        name: squad.name, description: squad.description, objective: squad.objective,
        knowledge_branch: squad.knowledgeBranch,
        lead: agentDraft({...squad.lead, prompt: joinPrompt(squad.lead)}),
        // parts and steps are used by their id, Conscientia keeps their settings
        members: Object.values(squad.members).map(member => agentDraft(member.kind === "agent" ? member : 
                                                    {id: member.id, name: member.name, description: "", tools: []})),
        pipeline: {
            nodes: ids.map(id => ({agent: id, ...squad.members[id].settings})),
            edges: allEdges(squad),
            limits: squad.limits,
            layout: Object.fromEntries(Object.entries(squad.layout).filter(([id]) => [START, FINISH, ...[...memories, ...buffers].map(({id: placed}) => placed), ...known].includes(id))),
            micro: Object.fromEntries(Object.entries(squad.micro).filter(([id]) => known.includes(id))),
            report_micro: squad.reportMicro,
            memories: memories.map(module => ({...module, name: module.name.trim() || "Memory"})),
            buffers: savedBuffers(squad)
        }
    }
}

const savedBuffers = ({buffers}) => buffers.map(buffer => ({...buffer, name: buffer.name.trim() || "Buffer"}))

export const toCheck = (squad) => ({
    lead: squad.lead.id,
    members: Object.keys(squad.members),
    edges: allEdges(squad),
    buffers: savedBuffers(squad),
    nodes: Object.values(squad.members).map(({id, settings}) => ({agent: id, ...settings})),
    new_agents: Object.fromEntries(Object.values(squad.members).filter(({isNew}) => isNew).map(({id, name}) => [id, name]))
})

export const nodeName = (squad, id) => 
    id === START || id === FINISH ? id : isModule(id) || isBuffer(id) ? [...squad.memories, ...squad.buffers].find(box => box.id === id)?.name : squad.members[id]?.name || (id === squad.lead.id ? squad.lead.name : id)

/**
 * the records of a test run that belong to one arrow, or to the Lead's line to one member. An arrow of a buffer has the 
 * records of every box that got data through it.
 */
export function exchangesFor(payload, {from, to}, buffers=[]){
    const buffer = buffers.find(({id}) => id === from || id === to)
    const sources = buffer?.id === from ? buffer.from : [from]
    const targets = buffer?.id === to ? buffer.to : [to]
    return (payload?.exchanges || []).filter(exchange => targets.includes(exchange.to) && (from === LEAD || sources.includes(exchange.from)))
}

/**
 * the last task of a test run that a member did
 */
export const lastExchange = (payload, id) => exchangesFor(payload, {from: LEAD, to: id}).at(-1)

/**
 * @returns {string[]} - what a test run said on an arrow without having it from any data
 */
export function flagsFor(payload, arrow, buffers){
    if (arrow.to === FINISH) return payload?.position === arrow.from ? payload.final_unbacked || [] : []
    return exchangesFor(payload, arrow, buffers).flatMap(({task_unbacked, unbacked}) => [...task_unbacked, ...unbacked])
}
