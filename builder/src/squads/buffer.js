import { useCallback, useEffect, useState } from "react"

import { Button, Input, InputNumber, Popconfirm, Segmented, Select, Tabs, Tag } from "antd"
import { DeleteOutlined, DownloadOutlined, SaveFilled, SaveOutlined } from "@ant-design/icons"

import { request } from "./api"
import { Exchange } from "./arrowPanel"
import { dataLabel } from "./guide"
import { LEVELS } from "./levels"
import { BUFFER_LIMIT, FINISH, checksOf, exchangesFor, nodeName, slug } from "./model"
import { Field } from "./nodePanel"
import { Data } from "./values"

const EMPTY = {}

const ORGANIZE = [
    {value: "item", label: "One section for each file or result"}, {value: "heading", label: "Split at headings"}, 
    {value: "size", label: "Split into pieces of 8,000 characters"}
]
const ORGANIZE_NOTES = {
    item: "Each file, page or result that comes in is one section.",
    heading: "Text is split at lines that start with #. To let an agent organize the content, put it before the buffer and tell it to write a heading above each part.",
    size: "Long text is cut between paragraphs, so one section is as much as an agent reads at once."
}

const count = (number, word) => `${number.toLocaleString("en-US")} ${word}${number === 1 ? "" : "s"}`

export const bufferHolding = (sections) => sections.length ? `Holding ${count(sections.length, "section")}` : "Empty until a run"


/**
 * what the buffers of a saved squad hold
 * 
 * @param {string} squadId - empty for a squad without buffers, or one that is not saved yet
 */
export function useBuffers(squadId){

    const [found, setFound] = useState({squadId: "", buffers: EMPTY, error: ""})

    const refresh = useCallback(async () => {
        if (!squadId) return
        try {
            const {buffers} = await request(`/squads/${squadId}/buffers`)
            setFound({squadId, buffers, error: ""})
        } catch (err) {
            setFound({squadId, buffers: EMPTY, error: err.message})
        }
    }, [squadId])

    useEffect(() => { refresh() }, [refresh])

    const {buffers, error} = found.squadId === squadId ? found : {buffers: EMPTY, error: ""}

    /**
     * sends a change to Conscientia and reads the sections again
     */
    const send = async (path, body) => {
        await request(`/squads/${squadId}/buffers${path}`, body)
        await refresh()
    }

    const read = useCallback((id) => request(`/squads/${squadId}/buffers/${id}`), [squadId])

    return {sectionsOf: (id) => buffers[id] || [], error, refresh, send, read}
}

function download(name, text){
    const link = document.createElement("a")
    link.href = URL.createObjectURL(new Blob([text], {type: "text/plain"}))
    link.download = `${slug(name) || "section"}.txt`
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}


/**
 * one section: how it starts, and its whole text once it is opened
 */
function Section({section, read, act}){

    const {id, title, name, kind, chars, preview, saved} = section
    const [text, setText] = useState(null)
    const [problem, setProblem] = useState("")

    const load = async () => {
        const found = text ?? (await read(id)).text
        setText(found)
        return found
    }
    const attempt = (work) => work().catch(err => setProblem(err.message))

    return (
        <details className="tw-rounded-md tw-bg-white tw-border-solid tw-border-[1px] tw-border-gray-300 tw-p-2 tw-text-sm" data-section={title}
                    onToggle={(e) => e.target.open && attempt(load)}>
            <summary className="tw-cursor-pointer tw-break-words">
                <b>{title}</b> {saved && <Tag color="purple">Saved</Tag>}
                <span className="tw-block tw-text-xs tw-text-gray-600">{count(chars, "character")} of {dataLabel(kind)}, from {name}</span>
                <span className="tw-block tw-text-gray-700 tw-line-clamp-2">{preview}</span>
            </summary>
            <div className="tw-flex tw-flex-col tw-gap-2 tw-mt-2">
                {problem ? <div role="alert" className="tw-text-red-600">{problem}</div> : <Data>{text ?? "Loading..."}</Data>}
                <div className="tw-flex tw-flex-wrap tw-gap-2">
                    <Button size="small" icon={saved ? <SaveFilled /> : <SaveOutlined />} title="A saved section stays when a new run comes in, and later runs use it"
                            onClick={() => act("/save", {section_ids: [id], saved: !saved})}>{saved ? "Don't keep" : "Save"}</Button>
                    <Button size="small" icon={<DownloadOutlined />} onClick={() => attempt(async () => download(title, await load()))}>Download</Button>
                    <Button size="small" danger icon={<DeleteOutlined />} onClick={() => act("/delete", {section_ids: [id]})}>Delete</Button>
                </div>
            </div>
        </details>
    )
}

/**
 * everything a buffer holds
 */
function Held({buffer, buffered}){

    const {sectionsOf, error, send, read} = buffered
    const sections = sectionsOf(buffer.id)
    const [search, setSearch] = useState("")
    const [problem, setProblem] = useState("")

    const act = async (...change) => {
        setProblem("")
        try {
            await send(...change)
        } catch (err) {
            setProblem(err.message)
        }
    }

    const words = search.toLowerCase().split(/\s+/).filter(Boolean)
    const shown = sections.filter(({title, name, preview}) => words.every(word => `${title} ${name} ${preview}`.toLowerCase().includes(word)))
    const ids = sections.map(({id}) => id)
    const allSaved = sections.every(({saved}) => saved)

    return (
        <div className="tw-flex tw-flex-col tw-gap-2" data-buffer-held>
            {(problem || error) && <div role="alert" className="tw-text-sm tw-text-red-600 tw-break-words">{problem || error}</div>}
            {!sections.length && !error && 
                <div className="tw-text-sm tw-text-gray-600">
                    {buffer.from.length ? "Nothing yet. Run the squad, and what comes in is held here." : "Nothing yet. First connect a box: drag from the dot on the box to this buffer."}
                </div>}
            {sections.length > 0 && 
                <>
                    <div className="tw-text-sm tw-text-gray-600">A new run replaces what is not saved. Saved sections stay, and later runs use them.</div>
                    <div className="tw-flex tw-gap-2">
                        <Button size="small" icon={<SaveOutlined />} onClick={() => act("/save", {section_ids: ids, saved: !allSaved})}>{allSaved ? "Don't keep any" : "Save all"}</Button>
                        <Popconfirm title="Empty this buffer?" description="What it holds can't be brought back, saved sections too." okText="Empty" okButtonProps={{danger: true}}
                                    onConfirm={() => act("/delete", {section_ids: ids})}>
                            <Button size="small" danger icon={<DeleteOutlined />}>Empty it</Button>
                        </Popconfirm>
                    </div>
                    {sections.length > 5 && <Input value={search} allowClear placeholder="Search" aria-label="Search the sections" onChange={(e) => setSearch(e.target.value)} />}
                </>}
            {shown.map(section => <Section key={section.id} section={section} read={read} act={act} />)}
            {sections.length > 0 && !shown.length && <div className="tw-text-sm tw-text-gray-600">Nothing matches.</div>}
        </div>
    )
}

/**
 * the boxes on both sides of a buffer, how it organizes what comes in, and what agents get
 */
function Links({buffer, squad, checks, arrow, refuses, onChange}){

    const boxes = (side) => [...Object.values(squad.members).map(({id, name}) => ({id, name})), ...(side === "to" ? [{id: FINISH, name: "FINISH (the Lead's answer)"}] : [])]
        .map(({id, name}) => {
            const problem = !buffer[side].includes(id) && refuses(buffer, id, side)
            return {value: id, label: name, disabled: Boolean(problem), title: problem || undefined}
        })
    const arrows = arrow ? checksOf(squad, checks, arrow) : checks.filter(({from, to}) => buffer.from.includes(from) && buffer.to.includes(to))

    return (
        <div className="tw-flex tw-flex-col tw-gap-3 tw-text-sm">
            <Field label="Comes from">
                <Select mode="multiple" value={buffer.from} options={boxes("from")} placeholder="Choose boxes" aria-label="Comes from" onChange={(from) => onChange({from})} />
            </Field>
            <Field label="Goes to">
                <Select mode="multiple" value={buffer.to} options={boxes("to")} placeholder="Choose boxes" aria-label="Goes to" onChange={(to) => onChange({to})} />
            </Field>
            <Field label="Organize">
                <Select value={buffer.organize} options={ORGANIZE} aria-label="Organize" onChange={(organize) => onChange({organize})} />
            </Field>
            <div className="tw-text-gray-600">{ORGANIZE_NOTES[buffer.organize]}</div>
            <Field label="An agent gets all the text up to">
                <InputNumber min={500} max={100000} step={500} value={buffer.limit} aria-label="Characters" addonAfter="characters" onChange={(limit) => onChange({limit: limit ?? BUFFER_LIMIT})} />
            </Field>
            <Field label="Longer than that, it gets">
                <Segmented value={buffer.give} options={[{value: "list", label: "A list to open"}, {value: "text", label: "A share of each"}]} onChange={(give) => onChange({give})} />
            </Field>
            <div className="tw-text-gray-600">
                {buffer.give === "list" ? "The agent sees how each section starts and opens the ones it needs. If it opens none, it is asked again with a share of each section." 
                                        : "The limit is shared between the sections, and each is cut at its share. Good for very small models."}
            </div>
            <Field label="Shape for steps and parts">
                <Segmented value={buffer.shape || "match"} options={[{value: "match", label: "Match the next box"}, {value: "as_is", label: "As it came in"}]} 
                            onChange={(shape) => onChange({shape})} />
            </Field>
            <div className="tw-text-gray-600">
                {buffer.shape === "as_is" ? "They get whole sections, and only those that already are the kind of data they take."
                                            : "They get the kind of data they take: web addresses, file names or searches picked out of text, or data written as text. The sections here don't change."}
            </div>
            {arrows.map(({from, to, level, message}) => (
                <div key={`${from} ${to}`} className="tw-rounded-md tw-border-solid tw-border-[1px] tw-p-2" style={{borderColor: LEVELS[level].color}}>
                    <b style={{color: LEVELS[level].color}}>{LEVELS[level].sign} {nodeName(squad, from)} → {nodeName(squad, to)}</b>
                    <div>{message}</div>
                </div>
            ))}
        </div>
    )
}


/**
 * one buffer, or one of its arrows
 */
function BufferPanel({buffer, squad, buffered, payload, checks, arrow, refuses, tab, onTabChange, onChange, onRemove}){

    // for the buffer itself: every box that got data from it
    const given = arrow ? exchangesFor(payload, arrow, [buffer]) : buffer.to.flatMap(to => exchangesFor(payload, {from: buffer.id, to}, [buffer]))

    return (
        <div className="tw-flex tw-flex-col tw-gap-2" data-buffer-panel>
            <Field label="Buffer">
                <Input value={buffer.name} maxLength={40} aria-label="Name of the buffer" onChange={(e) => onChange({name: e.target.value})} />
            </Field>
            <Tabs size="small" activeKey={tab || (arrow ? (given.length > 0 ? "given" : "links") : "held")} onChange={onTabChange} items={[
                {key: "held", label: bufferHolding(buffered.sectionsOf(buffer.id)), children: <Held buffer={buffer} buffered={buffered} />},
                {key: "links", label: "Settings", children: <Links buffer={buffer} squad={squad} checks={checks} arrow={arrow} refuses={refuses} onChange={onChange} />},
                {key: "given", label: "Last test", children: given.length > 0
                    ? <div className="tw-flex tw-flex-col tw-gap-3">{given.map(exchange => (
                        <div key={exchange.task_id}>
                            <b className="tw-text-sm">Given to {nodeName(squad, exchange.to)}</b>
                            <Exchange squad={squad} exchange={exchange} />
                        </div>))}</div>
                    : <div className="tw-text-sm tw-text-gray-600">{payload ? "No box got data from this buffer in the last test." : "Test the squad to see what the next box gets."}</div>}
            ]} />
            <Button danger onClick={onRemove}>{arrow ? "Remove arrow" : "Remove from squad"}</Button>
        </div>
    )
}

/**
 * what a buffer picked out of its sections for one box
 */
const Shape = ({box, kind, found, used, held, empty}) => (
    <div className="tw-text-gray-600 tw-break-words" data-buffer-shape>
        {found ? `${box} got ${dataLabel(kind)}: ${count(found, "item")} from ${used} of ${count(held, "section")}.` : `Nothing here is what ${box} takes (${dataLabel(kind)}).`}
        {found > 0 && empty.length > 0 && ` Nothing in: ${empty.join(", ")}.`}
    </div>
)

/**
 * what each buffer did in the last run
 */
export function BufferReport({buffers, onOpen}){
    return (
        <div className="tw-text-sm tw-flex tw-flex-col tw-gap-1" data-buffer-report>
            <div className="tw-font-medium">Buffers</div>
            {buffers.map(({id, name, held, used, opened, shaped=[], problem}) => (
                <div key={id}>
                    <b>{name}</b> {held ? `holds ${count(held, "section")}` : "got nothing in this run"}.{used.length > 0 && ` Used by ${used.join(", ")}.`}
                    {opened.length > 0 && ` Opened: ${opened.join(", ")}.`}{" "}
                    {onOpen && <Button size="small" onClick={() => onOpen(id)}>Open</Button>}
                    {shaped.filter(({changed, found}) => changed || !found).map(shape => <Shape key={shape.box} {...shape} />)}
                    {problem && <div role="alert" className="tw-text-red-600 tw-break-words">{problem}</div>}
                </div>
            ))}
        </div>
    )
}


export default BufferPanel
