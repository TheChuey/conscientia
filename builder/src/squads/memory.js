import { useCallback, useEffect, useState } from "react"

import { Button, Checkbox, Input, InputNumber, Popconfirm, Select, Switch, Tabs, Tag } from "antd"
import { CheckOutlined, DeleteOutlined, EditOutlined, PushpinFilled, PushpinOutlined } from "@ant-design/icons"

import { request } from "./api"
import { Field } from "./nodePanel"
import { canRead } from "./model"

const KINDS = {
    fact: {label: "Fact", many: "Facts, with their source", color: "blue"},
    preference: {label: "Preference", many: "How you want things done", color: "purple"},
    lesson: {label: "Lesson", many: "What worked and what failed", color: "orange"},
    answer: {label: "Past answer", many: "Your requests and their answers", color: "green"}
}
const KIND_OPTIONS = Object.entries(KINDS).map(([value, {label}]) => ({value, label}))

const USES = {read: "Reads notes", save: "Saves notes", both: "Reads and saves"}

const day = (time) => new Date(time).toLocaleDateString()


/**
 * the notes a saved squad keeps between its runs
 * 
 * @param {string} squadId - empty for a squad without a Memory block, or one that is not saved yet
 */
export function useMemory(squadId){

    const [found, setFound] = useState({squadId: "", notes: [], error: ""})

    const refresh = useCallback(async () => {
        if (!squadId) return
        try {
            const {notes} = await request(`/squads/${squadId}/memory`)
            setFound({squadId, notes, error: ""})
        } catch (err) {
            setFound({squadId, notes: [], error: err.message})
        }
    }, [squadId])

    useEffect(() => { refresh() }, [refresh])

    const {notes, error} = found.squadId === squadId ? found : {notes: [], error: ""}

    /**
     * sends a change to Conscientia and reads the notes again
     */
    const send = async (path, body, method) => {
        await request(`/squads/${squadId}/memory${path}`, body, method)
        await refresh()
    }

    return {ready: Boolean(squadId), notes, error, waiting: notes.filter(({status}) => status === "waiting"), refresh, send}
}


/**
 * the fields of one note, to write a new one or change one
 */
function NoteForm({note={kind: "fact", text: "", source: ""}, okText, onSave, onCancel}){

    const [draft, setDraft] = useState({kind: note.kind, text: note.text, source: note.source})

    return (
        <div className="tw-flex tw-flex-col tw-gap-2">
            <Select value={draft.kind} options={KIND_OPTIONS} aria-label="Kind of note" onChange={(kind) => setDraft({...draft, kind})} />
            <Input.TextArea autoSize={{minRows: 2, maxRows: 8}} maxLength={600} value={draft.text} placeholder="What should the squad remember?" 
                            aria-label="Note" onChange={(e) => setDraft({...draft, text: e.target.value})} />
            <Input value={draft.source} maxLength={300} placeholder="Source, if there is one" aria-label="Source" 
                    onChange={(e) => setDraft({...draft, source: e.target.value})} />
            <div className="tw-flex tw-gap-2">
                <Button type="primary" size="small" disabled={!draft.text.trim()} onClick={() => onSave(draft)}>{okText}</Button>
                <Button size="small" onClick={onCancel}>Cancel</Button>
            </div>
        </div>
    )
}

function Note({note, act}){

    const [editing, setEditing] = useState(false)
    const {id, kind, text, source, status, pinned, run_id: runId, created_at: created} = note
    const waiting = status === "waiting"
    const change = (update) => act(`/${id}`, update, "PATCH")

    return (
        <div className={`tw-p-2 tw-rounded-md tw-border-solid tw-border-[1px] tw-text-sm tw-flex tw-flex-col tw-gap-1 
                            ${waiting ? "tw-bg-orange-50 tw-border-orange-300" : "tw-bg-white tw-border-gray-300"}`} data-note={status}>
            {editing 
                ? <NoteForm note={note} okText="Save note" onCancel={() => setEditing(false)}
                            onSave={async (draft) => { if (await change(draft)) setEditing(false) }} />
                : <>
                    <div className="tw-flex tw-gap-1 tw-place-items-center">
                        <Tag color={KINDS[kind].color} className="tw-m-0">{KINDS[kind].label}</Tag>
                        {waiting && <b className="tw-text-orange-700">Waits for your OK</b>}
                        <span className="tw-ml-auto tw-flex">
                            {!waiting && 
                                <Button type="text" size="small" icon={pinned ? <PushpinFilled /> : <PushpinOutlined />} aria-pressed={pinned}
                                        title={pinned ? "Unpin" : "Pin: always give this note"} aria-label={pinned ? "Unpin note" : "Pin note"} 
                                        onClick={() => change({pinned: !pinned})} />}
                            <Button type="text" size="small" icon={<EditOutlined />} title="Edit" aria-label="Edit note" onClick={() => setEditing(true)} />
                            <Button type="text" size="small" danger icon={<DeleteOutlined />} title="Delete" aria-label="Delete note" 
                                    onClick={() => act("/delete", {note_ids: [id]})} />
                        </span>
                    </div>
                    <div className="tw-break-words">{text}</div>
                    {source && <div className="tw-text-gray-600 tw-break-all">Source: {source}</div>}
                    <div className="tw-text-gray-600">
                        {day(created)}, {runId 
                            ? <a href={`${CONSCIENTIA_URL}/run-inspector?run=${encodeURIComponent(runId)}`} target="_blank" rel="noopener noreferrer">from this run</a> 
                            : "written by you"}
                    </div>
                    {waiting && <div><Button size="small" type="primary" icon={<CheckOutlined />} onClick={() => act("/approve", {note_ids: [id]})}>Keep</Button></div>}
                </>}
        </div>
    )
}

/**
 * every note of the squad: search, write, keep, change, pin and delete
 */
function Notes({memory}){

    const {ready, notes, waiting, error, send} = memory
    const [search, setSearch] = useState("")
    const [kind, setKind] = useState("")
    const [adding, setAdding] = useState(false)
    const [problem, setProblem] = useState("")

    if (!ready) return <div className="tw-text-sm">Save the squad first. Its notes are kept in its folder.</div>

    const act = async (...change) => {
        setProblem("")
        try {
            await send(...change)
            return true
        } catch (err) {
            setProblem(err.message)
            return false
        }
    }

    const words = search.toLowerCase().split(/\s+/).filter(Boolean)
    const shown = notes.filter(note => (!kind || note.kind === kind) && words.every(word => `${note.text} ${note.source}`.toLowerCase().includes(word)))
    // what needs an answer comes first, then the pinned notes
    const rank = ({status, pinned}) => status === "waiting" ? 0 : pinned ? 1 : 2
    const ordered = [...shown].sort((one, other) => rank(one) - rank(other))
    const ids = (list) => ({note_ids: list.map(({id}) => id)})
    const filtered = shown.length !== notes.length

    return (
        <div className="tw-flex tw-flex-col tw-gap-2" data-notes>
            {(problem || error) && <div role="alert" className="tw-text-sm tw-text-red-600 tw-break-words">{problem || error}</div>}

            {waiting.length > 0 && 
                <div className="tw-flex tw-flex-wrap tw-gap-2 tw-place-items-center tw-text-sm">
                    <span>{waiting.length} {waiting.length === 1 ? "note waits" : "notes wait"} for your OK.</span>
                    <Button size="small" type="primary" onClick={() => act("/approve", ids(waiting))}>Keep all</Button>
                    <Button size="small" danger onClick={() => act("/delete", ids(waiting))}>Discard all</Button>
                </div>}

            {adding 
                ? <NoteForm okText="Add note" onCancel={() => setAdding(false)}
                            onSave={async (draft) => { if (await act("", draft)) setAdding(false) }} />
                : <Button onClick={() => setAdding(true)}>Write a note</Button>}

            {notes.length > 0 && 
                <div className="tw-flex tw-gap-2">
                    <Input value={search} allowClear placeholder="Search notes" aria-label="Search notes" onChange={(e) => setSearch(e.target.value)} />
                    <Select value={kind} className="tw-w-[130px] tw-shrink-0" aria-label="Show" onChange={setKind} options={[{value: "", label: "All kinds"}, ...KIND_OPTIONS]} />
                </div>}

            {ordered.map(note => <Note key={note.id} note={note} act={act} />)}
            {notes.length === 0 && !error && <div className="tw-text-sm tw-text-gray-600">No notes yet. Run the squad, or write one.</div>}
            {notes.length > 0 && !shown.length && <div className="tw-text-sm tw-text-gray-600">No note matches.</div>}

            {shown.length > 1 && 
                <Popconfirm title={`Delete ${shown.length} notes?`} description="They can't be brought back." okText="Delete" okButtonProps={{danger: true}}
                            onConfirm={() => act("/delete", ids(shown))}>
                    <Button danger size="small" className="tw-self-start">{filtered ? "Delete the notes shown" : "Delete all notes"}</Button>
                </Popconfirm>}
        </div>
    )
}

/**
 * which boxes use the memory, and how
 */
function Links({squad, onChange}){

    const {links} = squad.memory

    const setLink = (id, use) => {
        const {[id]: before, ...rest} = links
        onChange({links: use ? {...rest, [id]: use} : rest})
    }

    return (
        <div className="tw-flex tw-flex-col tw-gap-3">
            <div className="tw-text-sm tw-text-gray-600">A box that reads is given the notes that fit the request. From a box that saves, new notes are 
                taken when the run ends. Parts and steps work from fixed data, so they can only save.</div>
            {[squad.lead, ...Object.values(squad.members)].filter(({kind}) => kind !== "missing").map(({id, name}) => (
                <Field key={id} label={name}>
                    <Select value={links[id] || ""} aria-label={`Memory of ${name}`} onChange={(use) => setLink(id, use)} options={[
                        {value: "", label: "Not linked"}, 
                        ...(canRead(squad, id) ? ["read", "save", "both"] : ["save"]).map(use => ({value: use, label: USES[use]}))
                    ]} />
                </Field>
            ))}
        </div>
    )
}

const Settings = ({memory: {keep, approval, max_notes: maxNotes}, onChange}) => (
    <div className="tw-flex tw-flex-col tw-gap-4 tw-text-sm">
        <div className="tw-flex tw-flex-col tw-gap-1">
            <span className="tw-font-medium">What to keep</span>
            <Checkbox.Group value={keep} onChange={(chosen) => onChange({keep: chosen})} className="tw-flex tw-flex-col tw-gap-1"
                            options={Object.entries(KINDS).map(([value, {many}]) => ({value, label: many}))} />
        </div>
        <label className="tw-flex tw-gap-2 tw-place-items-center">
            <Switch size="small" checked={approval} onChange={(on) => onChange({approval: on})} />
            <span>New notes wait for my OK</span>
        </label>
        {!approval && <div className="tw-text-orange-700">A wrong note will reach every later run until you delete it.</div>}
        <Field label="Most notes a box is given">
            <InputNumber min={1} max={20} value={maxNotes} onChange={(value) => onChange({max_notes: value ?? 8})} />
        </Field>
        <div className="tw-text-gray-600">Pinned notes come first, then your preferences, then the notes that share the most words with the request.</div>
    </div>
)


/**
 * the Memory block: its notes, the boxes it is linked to and its settings
 */
function MemoryPanel({squad, memory, tab="notes", onTabChange, onChange, onRemove}){

    const page = (key, label, children) => ({key, label, children})

    return (
        <div className="tw-flex tw-flex-col tw-gap-2" data-memory-panel>
            <div className="tw-text-lg tw-font-medium">Memory</div>
            <div className="tw-text-sm tw-text-gray-600">What this squad remembers from one run to the next.</div>
            <Tabs size="small" activeKey={tab} onChange={onTabChange} items={[
                page("notes", `Notes (${memory.notes.length})`, <Notes key={squad.id} memory={memory} />),
                page("links", "Links", <Links squad={squad} onChange={onChange} />),
                page("settings", "Settings", <Settings memory={squad.memory} onChange={onChange} />)
            ]} />
            <Button danger onClick={onRemove}>Remove from squad</Button>
            <div className="tw-text-sm tw-text-gray-600">Removing the block keeps its notes. They are back when you add it again.</div>
        </div>
    )
}

/**
 * what the last test run did with the memory
 */
export function MemoryReport({report, onOpen}){

    const {used, saved, waiting, problem} = report

    return (
        <div className="tw-text-sm tw-flex tw-flex-col tw-gap-1" data-memory-report>
            <div className="tw-font-medium">Memory</div>
            <div>
                {used.length ? `Used ${used.length} ${used.length === 1 ? "note" : "notes"}. ` : "Used no notes. "}
                {saved.length ? `${saved.length} new ${saved.length === 1 ? "note" : "notes"}${waiting ? " to check" : ""}. ` : "Nothing new to keep. "}
                {onOpen && <Button size="small" onClick={onOpen}>Open notes</Button>}
            </div>
            {problem && <div role="alert" className="tw-text-red-600 tw-break-words">{problem}</div>}
        </div>
    )
}


export default MemoryPanel
