import { useCallback, useEffect, useRef, useState } from "react"

import { DeleteOutlined, ZoomInOutlined } from "@ant-design/icons"
import { Button, Checkbox, Input, Modal, Tabs, Tooltip, message } from "antd"

import PartGroups from "../components/partGroups"
import SizablePane from "../components/sizablePane"
import { request } from "./api"
import ArrowPanel from "./arrowPanel"
import BufferPanel, { useBuffers } from "./buffer"
import { FINISH, START, MAX_BUFFERS, MAX_MODULES, allEdges, besideBox, bufferPlace, checksOf, freePlace, fromDetail, fromPart, fromStep, isBuffer, isModule, leaveBuffers, leaveGroup, memoryUse, modulePlace, newAgent, newBuffer, newModule, newSquad, nodeName, slug, toCheck, toSave, unlink } from "./model"
import KnowledgePanel, { BranchSelect, KnowledgeWarning, useKnowledge } from "./knowledge"
import LeadPanel from "./leadPanel"
import { PartSides, hasSides } from "./partChoice"
import LookInside from "./lookInside"
import MemoryPanel, { useMemory } from "./memory"
import NodePanel, { Field } from "./nodePanel"
import RunReport from "./runReport"
import SquadCanvas from "./squadCanvas"
import { guideOf } from "./guide"
import { DataLine } from "./inOut"
import { functionIcon } from "./symbols"
import useSquadRun from "./useSquadRun"

const memberFrom = (type, item) => type === "part" ? fromPart(item) : fromStep(item)

const worst = (checks) => ["break", "check", "ok"].map(level => checks.find(check => check.level === level)).find(Boolean)

const CONSCIENTIA_ORIGIN = new URL(CONSCIENTIA_URL).origin

const EMPTY_CATALOG = {parts: [], steps: [], tools: []}


function PaletteItem({item, name, icon, hint, data, sides, description, used, onAdd, onLook}){
    return (
        <div className="tw-relative">
            <Tooltip title={description} placement="right" mouseEnterDelay={0.5}>
                <button type="button" draggable={!used} disabled={used} onClick={onAdd} data-item={name}
                        onDragStart={(e) => e.dataTransfer.setData("application/x-conscientia", JSON.stringify(item))}
                        className={`tw-w-full tw-text-left tw-p-2 tw-rounded-md tw-border-solid tw-border-[1px] tw-border-gray-300 tw-bg-white
                                    tw-text-[15px] tw-text-black ${used ? "tw-opacity-40" : "tw-cursor-grab hover:tw-border-blue-500"}`}>
                    <span className={`tw-block tw-break-words ${onLook ? "tw-pr-6" : ""}`}><span className="tw-mr-2">{icon}</span>{name}</span>
                    {hint && <span className="tw-text-[13px] tw-leading-snug tw-text-gray-700 tw-line-clamp-3" data-hint>{hint}</span>}
                    {sides && <span className="tw-block tw-mt-1"><PartSides part={sides} wrap /></span>}
                    {data && 
                        <span className="tw-flex tw-flex-col tw-gap-0.5 tw-mt-1 tw-text-gray-700">
                            <DataLine side="In" label={data.takes.label} wrap />
                            <DataLine side="Out" label={data.gives.label} wrap />
                        </span>}
                </button>
            </Tooltip>
            {onLook && 
                <Button type="text" size="small" icon={<ZoomInOutlined />} title={`Look inside ${name}`} aria-label={`Look inside ${name}`} 
                        className="!tw-absolute tw-top-1 tw-right-1" onClick={onLook} />}
        </div>
    )
}

/**
 * asks for a name, for a new squad or a new agent
 */
function NameDialog({dialog, onClose}){

    const [name, setName] = useState("")
    const taken = dialog.taken(slug(name))

    const create = () => {
        dialog.onCreate(name.trim())
        onClose()
    }

    return (
        <Modal title={dialog.title} open onCancel={onClose} onOk={create} okText="Create" okButtonProps={{disabled: !slug(name) || taken}}>
            <Input value={name} placeholder="Name" aria-label="Name" maxLength={40} autoFocus onChange={(e) => setName(e.target.value)} />
            {taken && <div className="tw-text-red-500">That name is already used.</div>}
        </Modal>
    )
}


/**
 * the screen to draw a squad from parts, steps, agents and tools, and to test it
 */
function SquadDesigner({squadId, squads, onSaved, onDeleted, onDirtyChange, onSquadChange, shownRun, onRunShown}){

    const [catalog, setCatalog] = useState(EMPTY_CATALOG)
    const [squad, setSquad] = useState(null)
    const [dirty, setDirty] = useState(false)
    const [check, setCheck] = useState({arrows: [], problems: [], folder_problems: {}, folder_warnings: {}})
    const [selected, setSelected] = useState(null)
    const [dialog, setDialog] = useState(null)
    const [query, setQuery] = useState("")
    const [saving, setSaving] = useState(false)
    const [error, setError] = useState("")
    const squadRun = useSquadRun()
    const knowledge = useKnowledge()
    const [showLead, setShowLead] = useState(false)
    const [looking, setLooking] = useState(null) // the part, step or tool that is open to look inside
    const [large, setLarge] = useState(null) // the panel that is open over the whole screen: "details" or "run"
    const showDetailsLarge = useCallback((open) => setLarge(open ? "details" : null), [])
    const showRunLarge = useCallback((open) => setLarge(open ? "run" : null), [])
    const [version, setVersion] = useState(0) // counts the changes to parts and tools
    const [notify, notices] = message.useMessage()
    const [modal, dialogs] = Modal.useModal()
    const starter = useRef(null) // the window of the Squad Prompt Starter: {window, squadId}
    const starterSaved = useRef(null)

    const stored = squads.find(({id}) => id === squadId)
    const fixed = stored?.dedicated_pipeline // its steps are part of Conscientia's code

    const memory = useMemory(squad?.memories.length && stored?.id === squad.id ? squad.id : "")
    const [withoutMemory, setWithoutMemory] = useState(false)
    const refreshMemory = memory.refresh
    useEffect(() => { refreshMemory() }, [squadRun.taskStatus, squadRun.result, refreshMemory]) // a module fills up while the squad runs

    const buffered = useBuffers(squad?.buffers.length && stored?.id === squad.id ? squad.id : "")
    const refreshBuffers = buffered.refresh
    useEffect(() => { refreshBuffers() }, [squadRun.taskStatus, squadRun.result, refreshBuffers])

    useEffect(() => { onDirtyChange(dirty) }, [dirty, onDirtyChange])

    useEffect(() => {
        Promise.all([request("/agent-diagnostics/parts"), request("/conscientia-steps"), request("/tools")])
            .then(([{parts}, {steps}, {tools}]) => {
                setCatalog({parts, steps, tools})
                // a changed part can take or give something else than when it was put on the drawing
                setSquad(before => before && {...before, members: Object.fromEntries(Object.entries(before.members).map(([id, member]) => {
                    const part = member.kind === "part" && parts.find(found => found.id === id)
                    return [id, part ? {...fromPart(part), settings: member.settings} : member]
                }))})
            })
            .catch(err => setError(err.message))
    }, [version])

    useEffect(() => {
        if (!squadId || squad?.id === squadId) return
        let current = true
        setSquad(null)
        setSelected(null)
        setError("")
        setDirty(false)
        squadRun.reset()
        request(`/squads/${squadId}`)
            .then(detail => current && setSquad(fromDetail(squadId, detail)))
            .catch(err => current && setError(err.message))
        return () => { current = false }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [squadId])

    // a run from the list of test runs, once its squad is open
    const runIsReady = Boolean(shownRun) && squad?.id === shownRun.squad_id
    useEffect(() => {
        if (!runIsReady) return
        setQuery(shownRun.query)
        squadRun.open(shownRun)
        onRunShown()
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [runIsReady])

    // Conscientia has the rules, so a changed squad is sent to it
    const toCheckText = squad && JSON.stringify(toCheck(squad))
    useEffect(() => {
        if (!toCheckText) return
        let current = true
        request("/squads/check-arrows", JSON.parse(toCheckText))
            .then(found => current && setCheck(found))
            .catch(err => current && setError(err.message))
        return () => { current = false }
    }, [toCheckText, version])

    const change = (update) => {
        setSquad(before => ({...before, ...update(before)}))
        setDirty(true)
    }

    const changeMember = (id, update) => change(({members}) => ({members: {...members, [id]: {...members[id], ...update}}}))

    const addMember = (member, position) => {
        change(({members, layout}) => ({
            members: {...members, [member.id]: member},
            layout: {...layout, [member.id]: position || freePlace(layout)}
        }))
        setSelected({type: "node", id: member.id})
    }

    const addItem = ({type, id}, position, target) => {
        if (!squad) return notify.info("Choose a squad or make a new one first.")
        if (type === "memory") {
            const module = newModule(squad)
            change(({memories, layout}) => ({memories: [...memories, module], layout: {...layout, [module.id]: position || modulePlace(layout)}}))
            return setSelected({type: "memory", id: module.id, tab: "links"})
        }
        if (type === "buffer") return addBuffer([], [], position)
        if (type === "agent") {
            return setDialog({
                title: "New agent",
                taken: (name) => Object.keys(squad.members).includes(`${squad.id}-${name}`) || name === "lead",
                onCreate: (name) => addMember(newAgent(squad.id, name), position)
            })
        }
        if (type === "tool") {
            const agent = squad.members[target || (selected?.type === "node" ? selected.id : "")]
            if (agent?.kind !== "agent")
                return notify.info(agent?.kind === "part" ? "A part has its own tools. Drop the tool on an agent instead." 
                                                            : "Drop a tool on an agent. Add one with New agent.")
            if (!agent.tools.includes(id)) changeMember(agent.id, {tools: [...agent.tools, id]})
            return setSelected({type: "node", id: agent.id})
        }
        if (squad.members[id]) return
        const found = catalog[`${type}s`].find(item => item.id === id)
        addMember(memberFrom(type, found), position)
    }

    /**
     * adds a buffer. With boxes on both sides it takes the place of their straight arrow.
     */
    const addBuffer = (from=[], to=[], position) => {
        const buffer = newBuffer(squad, from, to)
        change(({buffers, edges, layout}) => ({
            buffers: [...buffers, buffer], layout: {...layout, [buffer.id]: position || bufferPlace(layout, buffer)},
            edges: edges.filter(([source, target]) => !from.includes(source) || !to.includes(target))
        }))
        setSelected({type: "buffer", id: buffer.id, tab: "links"})
    }

    const changeBuffer = (id, update) => change(({buffers, edges}) => {
        const changed = buffers.map(buffer => buffer.id === id ? {...buffer, ...update} : buffer)
        const {from, to} = changed.find(buffer => buffer.id === id)
        // data goes one way between two boxes: through the buffer or straight
        return {buffers: changed, edges: edges.filter(([source, target]) => !from.includes(source) || !to.includes(target))}
    })

    /**
     * why a box can't be connected to a buffer on one side, or ""
     */
    const bufferRefuses = (buffer, box, side) => {
        if (isBuffer(box) || isModule(box)) return "Connect a buffer to parts, steps and agents."
        if (box === squad.lead.id) return "To give the Lead what a buffer holds, connect the buffer to FINISH."
        if (side === "from" && box === START) return "START only has your request. Connect a box that returns something."
        if (box === START) return "Nothing can go into START."
        if (buffer[side === "from" ? "to" : "from"].includes(box)) return `${nodeName(squad, box)} is already on the other side of this buffer.`
        const pairs = side === "from" ? buffer.to.map(to => [box, to]) : buffer.from.map(from => [from, box])
        const twice = squad.buffers.some(({id, from, to}) => id !== buffer.id && pairs.some(([source, target]) => from.includes(source) && to.includes(target)))
        return twice ? "These boxes are already connected through another buffer." : ""
    }

    const linkBuffer = (id, box, side) => {
        const buffer = squad.buffers.find(found => found.id === id)
        const problem = bufferRefuses(buffer, box, side)
        if (problem) return notify.info(problem)
        if (!buffer[side].includes(box)) changeBuffer(id, {[side]: [...buffer[side], box]})
        setSelected({type: "buffer", id, tab: "links"})
    }

    const memoryOf = (box) => squad.memories.find(module => module.box === box)

    const changeModule = (id, update) => change((before) => {
        const first = update.box && !before.memories.find(module => module.id === id).box // later it stays where the user has it
        return {memories: before.memories.map(module => module.id === id ? {...module, ...update} : module), 
                layout: first ? besideBox(before, id, update.box) : before.layout}
    })

    /**
     * connects a memory module to its one box, drawn from either side. A module that has a box moves to the new one.
     */
    const linkModule = (id, box) => {
        if (box === START) return notify.info("START only has your request. Every card shows it already.")
        if (box === FINISH) return notify.info("The Lead writes the final answer. Connect the module to the Lead.")
        if (box !== squad.lead.id && !squad.members[box]) return
        const other = memoryOf(box)
        if (other && other.id !== id) return notify.info(`${nodeName(squad, box)} already has memory: ${other.name}.`)
        if (!other) changeModule(id, {box})
        setSelected({type: "memory", id, tab: "links"})
    }

    const connect = (from, to) => {
        if (from === to) return
        if (isModule(from) && isModule(to)) {
            notify.info("Join memories under Connection.")
            return setSelected({type: "memory", id: from, tab: "links"})
        }
        if (isBuffer(to)) return linkBuffer(to, from, "from")
        if (isBuffer(from)) return linkBuffer(from, to, "to")
        if (isModule(from)) return linkModule(from, to)
        if (isModule(to)) return linkModule(to, from)
        if (from === squad.lead.id) return
        if (to === START || to === squad.lead.id) return
        if (!allEdges(squad).some(([source, target]) => source === from && target === to))
            change(({edges}) => ({edges: [...edges, [from, to]]}))
        setSelected({type: "arrow", from, to})
    }

    const remove = () => {
        const buffer = selected?.type === "arrow" && squad.buffers.find(({id}) => id === selected.from || id === selected.to)
        if (buffer) {
            const side = buffer.id === selected.to ? "from" : "to"
            changeBuffer(buffer.id, {[side]: buffer[side].filter(box => box !== selected.from && box !== selected.to)})
        }
        else if (selected?.type === "arrow")
            change(({edges}) => ({edges: edges.filter(([from, to]) => from !== selected.from || to !== selected.to)}))
        else if (selected?.type === "node")
            change(({edges, members, memories, buffers}) => {
                const {[selected.id]: removed, ...rest} = members
                return {members: rest, edges: edges.filter(edge => !edge.includes(removed.id)), memories: unlink(memories, removed.id), buffers: leaveBuffers(buffers, removed.id)}
            })
        else if (selected?.type === "memory") {
            const {id} = selected
            const removeModule = () => {
                change(({memories, layout: {[id]: spot, ...layout}}) => ({memories: leaveGroup(memories, id).filter(module => module.id !== id), layout}))
                setSelected(null)
            }
            if (!memory.cardsOf(id).length) return removeModule()
            return modal.confirm({title: "Remove this memory module?", content: "What it holds is deleted when you save the squad.", 
                                    okText: "Remove", okButtonProps: {danger: true}, onOk: removeModule})
        }
        else if (selected?.type === "buffer") {
            const {id} = selected
            const removeBuffer = () => {
                // the boxes it connected stay connected, straight
                change(({buffers, layout: {[id]: spot, ...layout}, ...before}) => ({
                    edges: allEdges({edges: before.edges, buffers: buffers.filter(found => found.id === id)}), buffers: buffers.filter(found => found.id !== id), layout}))
                setSelected(null)
            }
            if (!buffered.sectionsOf(id).length) return removeBuffer()
            return modal.confirm({title: "Remove this buffer?", content: "Its boxes stay connected. What it holds is deleted when you save the squad.", 
                                    okText: "Remove", okButtonProps: {danger: true}, onOk: removeBuffer})
        }
        else return
        setSelected(null)
    }

    useEffect(() => {
        const removeWithKey = (event) => {
            if (event.key === "Delete" && !event.target.closest("input, textarea, [contenteditable]")) remove()
        }
        window.addEventListener("keydown", removeWithKey)
        return () => window.removeEventListener("keydown", removeWithKey)
    })

    const save = async () => {
        setSaving(true)
        setError("")
        try {
            const saved = squad
            const detail = await request(`/squads/${saved.id}`, toSave(saved), "PUT")
            // keep what was changed while it was being saved
            setSquad(now => now === saved ? fromDetail(saved.id, detail) : now)
            setDirty(false)
            await onSaved(saved.id)
            return true
        } catch (err) {
            setError(err.message)
            return false
        } finally {
            setSaving(false)
        }
    }

    const run = async () => {
        if (dirty && !(await save())) return
        squadRun.run(squad.id, query, squad.memories.length && withoutMemory ? {memory: false} : undefined)
    }

    const startNew = () => setDialog({
        title: "New squad",
        taken: (id) => squads.some(found => found.id === id),
        onCreate: (name) => {
            onSquadChange(null, () => {
                squadRun.reset()
                setSelected(null)
                setError("")
                setSquad(newSquad(name))
                setDirty(true)
            })
        }
    })

    const deleteSquad = () => modal.confirm({
        title: `Delete ${squad.name}?`,
        content: stored 
            ? "Its folder moves to library/.trash in your Conscientia folder. To get it back, move the folder to library/squads and take the date off its name."
            : "This squad was never saved, so it can't be brought back.",
        okText: "Delete",
        okButtonProps: {danger: true},
        onOk: async () => {
            if (stored) {
                try {
                    await request("/squads/delete", {name: squad.id})
                } catch (err) {
                    return setError(err.message)
                }
            }
            notify.success(`${squad.name} was deleted.`)
            squadRun.reset()
            setSquad(null)
            setSelected(null)
            setError("")
            setDirty(false)
            await onDeleted()
        }
    })

    const payload = squadRun.result?.result_payload
    const broken = check.arrows.filter(({level}) => level === "break").length

    const palette = (type, items) => items.map((item) => {
        const {id, name, description, copied_from} = item
        const guide = type !== "tool" && guideOf(memberFrom(type, item))
        const part = type === "part" && fromPart(item)
        return (
        <PaletteItem key={id || name} item={{type, id: id || name}} name={name} description={description} icon={functionIcon(type, copied_from || id)} 
                        hint={copied_from ? `Your copy of ${copied_from}` : guide ? guide.does : description} data={guide} sides={part && hasSides(part) && part}
                        used={Boolean(squad?.members[id])} onAdd={() => addItem({type, id: id || name})} 
                        onLook={() => setLooking({kind: type, id: id || name})} />
        )
    })

    const items = [...catalog.parts.map(fromPart), ...catalog.steps.map(fromStep)]

    /**
     * asks Conscientia how well each box can take an arrow from this one
     * @returns {Promise<Object<string, {level: string, message: string}>>} - by the id of the box
     */
    const tryConnect = async (from) => {
        const free = (buffer, box, side) => !buffer[side].includes(box) && !bufferRefuses(buffer, box, side)
        const held = isBuffer(from) || isModule(from) ? {} : Object.fromEntries(squad.buffers.filter(buffer => free(buffer, from, "from")).map(({id}) => 
            [id, {level: "ok", message: "The buffer holds what this box returns until the next box needs it."}]))
        if (isBuffer(from)) {
            const buffer = squad.buffers.find(({id}) => id === from)
            const targets = [...Object.keys(squad.members), FINISH].filter(id => free(buffer, id, "to"))
            const open = Object.fromEntries(targets.map(id => [id, {level: "ok", message: "It gets what the buffer holds."}]))
            if (!buffer.from.length) return open
            const tried = {...squad, buffers: squad.buffers.map(found => found.id === from ? {...found, to: [...found.to, ...targets]} : found)}
            try {
                const {arrows} = await request("/squads/check-arrows", toCheck(tried))
                return Object.fromEntries(targets.map(id => [id, worst(checksOf(tried, arrows, {from, to: id})) || open[id]]))
            } catch {
                return open
            }
        }
        if (isModule(from))
            return Object.fromEntries([squad.lead.id, ...Object.keys(squad.members)].filter(id => !memoryOf(id)).map(id => [id, {level: "ok", message: memoryUse(squad, id)}]))
        const modules = from === START || memoryOf(from) ? {} : Object.fromEntries(squad.memories.map(({id}) => 
            [id, {level: "ok", message: memoryUse(squad, from)}]))
        Object.assign(modules, held)
        if (from === squad.lead.id) return modules
        const draft = toCheck(squad)
        const isNew = (to) => to !== from && !draft.edges.some(([source, target]) => source === from && target === to)
        const added = [...draft.members, FINISH].filter(isNew).map(to => [from, to])
        try {
            const {arrows} = await request("/squads/check-arrows", {...draft, edges: [...draft.edges, ...added]})
            return {...modules, ...Object.fromEntries(arrows.filter(arrow => arrow.from === from && arrow.to !== from).map(arrow => [arrow.to, arrow]))}
        } catch {
            return modules // the arrow can be drawn without it, and is checked again when it is there
        }
    }

    /**
     * @returns {{uses: string[], tools: object[]}} - what a box does in a folder, and its tools that can have a folder of their own
     */
    const folderUseOf = ({id, kind, tools}) => {
        const used = catalog.tools.filter(tool => tools.includes(tool.name) && tool.folder_use)
        return {
            uses: kind === "step" ? [catalog.steps.find(step => step.id === id)?.folder_use].filter(Boolean) 
                                    : [...new Set(used.map(tool => tool.folder_use))],
            tools: kind === "agent" ? used.filter(tool => tool.own_folder) : []
        }
    }

    /**
     * opens a box in Conscientia's Squad Prompt Starter, in a window of its own. The window works on the saved squad, so 
     * the changes here are saved first.
     */
    const openPrompt = async (id) => {
        setSelected({type: "node", id, tab: "prompt"})
        if (fixed) return // it can't be edited, the details show its prompt
        if (dirty && check.problems.length > 0) 
            return notify.info(`The Squad Prompt Starter needs a saved squad. ${check.problems[0]}`)
        if (dirty && !(await save())) return
        const open = starter.current
        if (open && !open.window.closed && open.squadId === squad.id) {
            open.window.postMessage({type: "conscientia-show-agent", agentId: id}, CONSCIENTIA_ORIGIN)
            return open.window.focus()
        }
        const url = `${CONSCIENTIA_URL}/squad-developer?squad=${encodeURIComponent(squad.id)}&starter=${encodeURIComponent(id)}`
        const width = Math.min(1400, window.screen.availWidth - 80), height = Math.min(900, window.screen.availHeight - 80)
        const opened = window.open(url, "squad-prompt-starter", `popup,width=${width},height=${height},left=40,top=40`)
        if (!opened) return notify.warning("The browser blocked the window. Allow pop-ups for this page and press Prompt again.")
        starter.current = {window: opened, squadId: squad.id}
        opened.focus()
    }

    const loadSaved = async (id) => {
        try {
            const detail = await request(`/squads/${id}`)
            setSquad(now => now?.id === id ? fromDetail(id, detail) : now)
            setDirty(false)
            setSelected(null)
            setVersion(now => now + 1) // a changed part is a new copy
            await onSaved(id)
        } catch (err) {
            setError(err.message)
        }
    }

    // the Squad Prompt Starter's window saved the squad
    starterSaved.current = (id) => {
        if (squad?.id !== id) return
        if (!dirty) return loadSaved(id)
        modal.confirm({
            title: "The Squad Prompt Starter saved this squad",
            content: "Your drawing has changes that are not saved. Show the saved squad and lose them, or keep your drawing? Saving your drawing later replaces the new prompts.",
            okText: "Show the saved squad", cancelText: "Keep my drawing",
            onOk: () => loadSaved(id)
        })
    }
    useEffect(() => {
        const receive = ({origin, source, data}) => {
            if (origin === CONSCIENTIA_ORIGIN && source === starter.current?.window && data?.type === "conscientia-squad-saved")
                starterSaved.current(data.squadId)
        }
        window.addEventListener("message", receive)
        return () => window.removeEventListener("message", receive)
    }, [])

    const openTab = (tab) => setSelected({...selected, tab})

    const settings = () => {
        const buffer = squad.buffers.find(({id}) => [selected?.id, selected?.from, selected?.to].includes(id))
        if (buffer)
            return <BufferPanel key={buffer.id} buffer={buffer} squad={squad} buffered={buffered} payload={payload} checks={check.arrows} arrow={selected.type === "arrow" ? selected : null} 
                                refuses={bufferRefuses} tab={selected.tab} onTabChange={(tab) => setSelected({...selected, tab})} onRemove={remove} 
                                onChange={(update) => changeBuffer(buffer.id, update)} />
        if (selected?.type === "arrow" || selected?.type === "lead-line")
            return <ArrowPanel squad={squad} arrow={selected} payload={payload} finalAnswer={squadRun.result?.final_answer} onRemove={remove}
                                onBuffer={!fixed && selected.type === "arrow" && selected.from !== START && selected.from !== selected.to && squad.buffers.length < MAX_BUFFERS
                                            ? () => addBuffer([selected.from], [selected.to]) : undefined}
                                check={check.arrows.find(({from, to}) => from === selected.from && to === selected.to)} />
        if (selected?.type === "node")
            return <NodePanel node={squad.members[selected.id]} squad={squad} checks={check.arrows} items={items} knowledgeBranch={squad.knowledgeBranch} payload={payload} tab={selected.tab} onTabChange={openTab}
                                folderUse={folderUseOf(squad.members[selected.id])} folderProblems={check.folder_problems[selected.id]} folderWarning={check.folder_warnings?.[selected.id]}
                                prompt={catalog.parts.find(({id}) => id === selected.id)?.prompt} onLook={setLooking} tools={catalog.tools} onRemove={remove}
                                onChange={(update) => changeMember(selected.id, update)} />
        const module = selected?.type === "memory" && squad.memories.find(({id}) => id === selected.id)
        if (module)
            return <MemoryPanel key={module.id} module={module} squad={squad} memory={memory} tab={selected.tab} onTabChange={openTab} onRemove={remove} 
                                onChange={(update) => changeModule(module.id, update)} onJoin={(memories) => change(() => ({memories}))} />
        if (selected?.type === "lead")
            return <LeadPanel squad={squad} tab={selected.tab} onTabChange={openTab}
                                onChange={(update) => change(({lead}) => ({lead: {...lead, ...update}}))}
                                onConnect={(arrows) => change(({edges}) => ({edges: [...edges, ...arrows]}))} />
        return (
            <div className="tw-flex tw-flex-col tw-gap-3">
                <div className="tw-text-lg tw-font-medium">Squad</div>
                {[["name", "Name"], ["description", "Description"], ["objective", "Goal"]]
                    .map(([key, label]) => (
                        <Field key={key} label={label}>
                            <Input value={squad[key]} onChange={({target: {value}}) => change(() => ({[key]: value}))} />
                        </Field>
                    ))}
                <Field label="Knowledge branch">
                    <BranchSelect value={squad.knowledgeBranch} knowledge={knowledge} onChange={(branch) => change(() => ({knowledgeBranch: branch}))} />
                </Field>
                <div className="tw-text-sm tw-text-gray-600">Click a box or an arrow to see it here. Drag from the dot on a box to 
                    another box to connect them. Press Delete to remove what is selected.</div>
            </div>
        )
    }

    return (
        <div className="tw-w-full tw-h-[94vh] tw-flex">
            {notices}
            {dialogs}
            {dialog && <NameDialog dialog={dialog} onClose={() => setDialog(null)} />}
            {looking && 
                <LookInside block={looking} member={items.find(({kind, id}) => kind === looking.kind && id === looking.id)} prompt={catalog.parts.find(({id}) => id === looking.id)?.prompt} payload={payload} onOpen={setLooking} onClose={() => setLooking(null)} onChanged={() => setVersion(count => count + 1)}
                            onDrawing={looking.id in (squad?.members || {}) || Object.values(squad?.members || {}).some(({tools}) => tools.includes(looking.id))} />}

            <div className="pane tw-w-[calc(260px/var(--pane-zoom))] tw-shrink-0 tw-p-3 tw-bg-primaryBg tw-flex tw-flex-col tw-gap-2 tw-overflow-y-auto tw-box-border">
                <Button type="primary" className="tw-shrink-0" onClick={startNew} disabled={squadRun.running}>New squad</Button>
                {squad && 
                    <Tooltip title={stored?.builtin && "This squad comes with Conscientia, so it can't be deleted."} placement="right">
                        <Button danger className="tw-shrink-0" icon={<DeleteOutlined />} onClick={deleteSquad}
                                disabled={squadRun.running || saving || stored?.builtin}>Delete squad</Button>
                    </Tooltip>}
                <PaletteItem item={{type: "agent"}} name="New agent" icon={functionIcon("agent")} description="An agent you write yourself. You can give it tools." 
                                onAdd={() => addItem({type: "agent"})} />
                {!fixed && 
                    <PaletteItem item={{type: "memory"}} name="Memory" icon={functionIcon("memory")} hint="Gives a box memory" used={squad?.memories.length >= MAX_MODULES}
                                    description="Connect it to one box. It holds an exact copy of what went in and what came out, for the next runs too." 
                                    onAdd={() => addItem({type: "memory"})} />}
                {!fixed && 
                    <PaletteItem item={{type: "buffer"}} name="Buffer" icon={functionIcon("buffer")} hint="Holds data between boxes" used={squad?.buffers.length >= MAX_BUFFERS}
                                    description="Goes between two or more boxes. It holds what comes in, organized into sections, and the next box takes only what it needs." 
                                    onAdd={() => addItem({type: "buffer"})} />}
                <Tabs size="small" tabBarGutter={14} items={[
                    {key: "parts", label: "Parts", children: <PartGroups parts={catalog.parts}>{(parts) => palette("part", parts)}</PartGroups>},
                    {key: "steps", label: "Steps", children: palette("step", catalog.steps)},
                    {key: "tools", label: "Tools", children: palette("tool", catalog.tools)},
                    {key: "knowledge", label: "RAG", children: <KnowledgePanel knowledge={knowledge} />}
                ].map(tab => ({...tab, children: <div className="tw-flex tw-flex-col tw-gap-2">{tab.children}</div>}))} />
            </div>

            <div className="tw-flex-1 tw-min-w-0 tw-flex tw-flex-col">
                <div className="tw-flex tw-gap-3 tw-p-2 tw-place-items-center tw-bg-white tw-border-0 tw-border-b-[1px] tw-border-solid tw-border-gray-300">
                    <b>{squad?.name || "No squad"}</b>
                    {dirty && <span className="tw-text-sm tw-text-gray-600">Not saved</span>}
                    {broken > 0 && <span className="tw-text-sm tw-text-red-600">{broken} {broken === 1 ? "arrow" : "arrows"} will break</span>}
                    <div className="tw-ml-auto tw-flex tw-gap-2 tw-place-items-center">
                        {squad && <Checkbox checked={showLead} onChange={(e) => setShowLead(e.target.checked)}>Lead's lines</Checkbox>}
                        {squad && !dirty && 
                            <Button href={`${CONSCIENTIA_URL}/squad-developer`} target="_blank" rel="noopener noreferrer">Open Conscientia</Button>}
                        <Button type="primary" onClick={save} loading={saving} disabled={!squad || !dirty || fixed}>Save</Button>
                    </div>
                </div>

                {error && <div role="alert" className="tw-p-2 tw-text-sm tw-text-red-600 tw-bg-red-50">{error}</div>}
                {fixed && <div className="tw-p-2 tw-text-sm tw-bg-orange-50">Conscientia runs this squad with its own fixed steps, so it can be 
                    tested here but not changed.</div>}
                {squad && <KnowledgeWarning squad={squad} knowledge={knowledge} />}
                {squad && dirty && check.problems.length > 0 && 
                    <div className="tw-p-2 tw-text-sm tw-bg-orange-50" data-problems>
                        Before it can be saved: {check.problems.join(" ")}
                    </div>}

                {squad 
                    ? <SquadCanvas squad={squad} memory={memory} buffered={buffered} checks={check.arrows} payload={payload} taskStatus={squadRun.taskStatus} selected={selected} showLead={showLead}
                                    onSelect={setSelected} onOpen={() => setLarge("details")} onConnect={connect} onTryConnect={tryConnect} onDropItem={addItem} onPrompt={openPrompt}
                                    onMove={(id, position) => change(({layout}) => ({layout: {...layout, [id]: position}}))} />
                    : <div className="tw-flex-1 tw-p-6">{squadId && !error ? "Loading..." : "Choose a squad at the top left, or make a new one."}</div>}

                {squad && 
                    <SizablePane edge="bottom" name="run" title="Test run" maxShare={0.7} className="tw-bg-white"
                                    large={large === "run"} onLargeChange={showRunLarge}>
                        <RunReport query={query} onQueryChange={setQuery} onRun={run} squadRun={squadRun}
                                    onOpenModule={(id) => setSelected({type: "memory", id, tab: "held"})}
                                    onOpenBuffer={(id) => setSelected({type: "buffer", id, tab: "held"})}
                                    options={squad.memories.length > 0 && 
                                        <Checkbox checked={withoutMemory} onChange={(e) => setWithoutMemory(e.target.checked)}>Without memory</Checkbox>}
                                    disabled={saving || (dirty && check.problems.length > 0)} />
                    </SizablePane>}
            </div>

            {squad && 
                <SizablePane edge="right" name="details" title="Details" defaultSize={340} maxShare={0.6} className="tw-bg-primaryBg" data-settings
                                large={large === "details"} onLargeChange={showDetailsLarge}>
                    {settings()}
                </SizablePane>}
        </div>
    )
}


export default SquadDesigner
