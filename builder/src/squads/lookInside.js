import { useEffect, useState } from "react"

import { CompressOutlined } from "@ant-design/icons"
import { Button, Input, Modal, Popconfirm, Tag } from "antd"

import { request } from "./api"
import CallLog from "./callLog"
import PartChoice from "./partChoice"
import InOut from "./inOut"
import { KIND_ICONS, functionIcon } from "./symbols"

const DOERS = {code: {icon: "step", label: "Code"}, model: {icon: "agent", label: "Model"}}
const KIND_TITLES = {part: "Part", step: "Step", tool: "Tool"}


/**
 * one file of a stage: read-only, or a text box when the user owns the block
 */
function CodeFile({file, open, onToggle, text, onChange, onSave, saving}){

    const changed = text !== undefined && text !== file.code

    return (
        <div data-file={file.path}>
            <div className="tw-flex tw-gap-2 tw-place-items-center">
                <Button size="small" onClick={onToggle}>{open ? "Hide" : file.editable ? "Change" : "Show"}</Button>
                <code className="tw-text-sm tw-break-all">{file.path}</code>
            </div>
            {open && !file.editable && 
                <pre className="tw-m-0 tw-mt-2 long-text tw-overflow-auto tw-bg-gray-100 tw-p-3">{file.code}</pre>}
            {open && file.editable && 
                <div className="tw-flex tw-flex-col tw-gap-2 tw-mt-2">
                    <Input.TextArea value={text ?? file.code} autoSize={{minRows: 6}} spellCheck={false} wrap="off" 
                                    aria-label={file.name} style={{fontFamily: "monospace", fontSize: 15, lineHeight: 1.5}} 
                                    onChange={(e) => onChange(e.target.value)} />
                    <div className="tw-flex tw-gap-2">
                        <Button type="primary" size="small" loading={saving} disabled={!changed} onClick={onSave}>Save</Button>
                        <Button size="small" disabled={!changed} onClick={() => onChange(undefined)}>Undo changes</Button>
                    </div>
                </div>}
        </div>
    )
}

/**
 * one stage of a part, or the only one of a step or tool. What is behind it shows at once, and its Code or Model button hides it.
 */
function Stage({stage: {name, by, does, tools, files}, number, prompt, log, onOpenTool, fileProps}){

    const shown = by === "model" ? ["prompt"] : files.map(({path}) => path)
    const [open, setOpen] = useState(shown)
    const allOpen = shown.every(path => open.includes(path))

    const toggle = (path) => setOpen(open.includes(path) ? open.filter(other => other !== path) : [...open, path])

    return (
        <li className="tw-p-3 tw-bg-white tw-border-solid tw-border-[1px] tw-border-gray-300 tw-rounded-md tw-flex tw-flex-col tw-gap-2" data-stage={name}>
            <div className="tw-flex tw-gap-2 tw-place-items-center">
                <b>{number}{name}</b>
                <Button size="small" color={by === "model" ? "purple" : "primary"} variant="filled" icon={KIND_ICONS[DOERS[by].icon]} aria-expanded={allOpen}
                        title={`${allOpen ? "Hide" : "Show"} ${by === "model" ? "what the model is told" : "the code"}`} 
                        onClick={() => setOpen(allOpen ? open.filter(path => !shown.includes(path)) : [...new Set([...open, ...shown])])}>
                    {DOERS[by].label}
                </Button>
            </div>
            <div className="tw-text-sm">{does}</div>
            {open.includes("prompt") && 
                <div className="tw-text-sm" data-prompt>
                    What the model is told, followed by the question and the list from the stage before:
                    <pre className="tw-m-0 tw-mt-1 long-text tw-overflow-auto tw-bg-gray-100 tw-p-3 tw-whitespace-pre-wrap">{prompt}</pre>
                </div>}
            {tools.length > 0 && 
                <div className="tw-text-sm">Tools: {tools.map(tool => (
                    <Button key={tool} type="link" size="small" onClick={() => onOpenTool(tool)}>{tool}</Button>
                ))}</div>}
            {tools.length > 0 && log && <CallLog {...log} tools={tools} />}
            {files.map(file => (
                <CodeFile key={file.path} file={file} open={open.includes(file.path)} onToggle={() => toggle(file.path)} {...fileProps(file)} />
            ))}
        </li>
    )
}

/**
 * runs the test cases saved with a part. They use stored data and stored model replies, so they need no model.
 */
function SavedTests({partId, version}){

    const [result, setResult] = useState(null)
    const [error, setError] = useState("")
    const [running, setRunning] = useState(false)

    const run = async () => {
        setRunning(true)
        setError("")
        try {
            setResult(await request(`/agent-diagnostics/parts/${partId}/run`, {replay: true}))
        } catch (err) {
            setResult(null)
            setError(err.message)
        }
        setRunning(false)
    }

    // every saved change is tested at once
    useEffect(() => { if (version) run() }, [version]) // eslint-disable-line react-hooks/exhaustive-deps

    const cases = result?.cases.filter(({assessed}) => assessed) || []
    const failed = cases.filter(({passed}) => !passed)

    return (
        <div className="tw-flex tw-flex-col tw-gap-1 tw-text-sm" data-saved-tests>
            <div className="tw-flex tw-gap-3 tw-place-items-center">
                <Button onClick={run} loading={running}>Run its saved tests</Button>
                {result && <b className={failed.length ? "tw-text-red-600" : "tw-text-green-700"}>{cases.length - failed.length} of {cases.length} pass</b>}
            </div>
            {failed.map(({name, expected_status, status, problems}) => (
                <div key={name} className="tw-text-red-600">
                    {name}: expected {expected_status.replace(/_/g, " ")}, got {status?.replace(/_/g, " ")}. {problems.join(" ")}
                </div>
            ))}
            {error && <div role="alert" className="tw-text-red-600">{error}</div>}
        </div>
    )
}

/**
 * a large window with what a part, step or tool is made of: its stages in order, the code of each, who uses it. A copy can be changed or deleted.
 * 
 * @param {{kind: string, id: string}} block
 * @param {object} [member] - the part or step as a member of a squad, to show what goes in and out
 * @param {string} prompt - what the model of a part is told
 * @param {object} [payload] - the result of the run on the screen, for the log of calls
 * @param {boolean} onDrawing - if the squad on the screen has it, saved or not
 */
function LookInside({block, member, prompt, payload, onDrawing, onOpen, onClose, onChanged}){

    const {kind, id} = block
    const url = `/blocks/${kind}/${id}`

    const [inside, setInside] = useState(null)
    const [edits, setEdits] = useState({})
    const [error, setError] = useState("")
    const [busy, setBusy] = useState("")
    const [version, setVersion] = useState(0)
    const [copyName, setCopyName] = useState(null)
    const [modal, dialogs] = Modal.useModal()

    useEffect(() => {
        let current = true
        setInside(null)
        setEdits({})
        setError("")
        setVersion(0)
        request(url).then(found => current && setInside(found)).catch(err => current && setError(err.message))
        return () => { current = false }
    }, [url])

    const unsaved = inside?.stages.some(({files}) => files.some(({name, code, editable}) => editable && (edits[name] ?? code) !== code))

    const leave = (next) => unsaved 
        ? modal.confirm({title: "Leave without saving your changes?", okText: "Leave", cancelText: "Stay", onOk: next}) 
        : next()

    const attempt = async (name, action) => {
        setBusy(name)
        setError("")
        try {
            await action()
        } catch (err) {
            setError(err.message)
        }
        setBusy("")
    }

    const save = ({name}) => attempt(name, async () => {
        setInside(await request(url, {file: name, code: edits[name]}, "PUT"))
        setEdits(({[name]: saved, ...rest}) => rest)
        setVersion(version + 1)
        onChanged()
    })

    const copy = () => attempt("copy", async () => {
        const made = await request(`${url}/copy`, {name: copyName})
        setCopyName(null)
        onChanged()
        onOpen({kind, id: made.id})
    })

    const remove = () => attempt("delete", async () => {
        await request(url, undefined, "DELETE")
        onChanged()
        onClose()
    })

    const users = inside?.used_by || []
    const used = users.length > 0 || onDrawing

    return (
        <Modal open className="large-window" width="90vw" footer={null} closable={false} onCancel={() => leave(onClose)}
                title={
                    <div className="tw-flex tw-gap-3 tw-place-items-center tw-justify-between">
                        <span>{inside ? <>{functionIcon(kind, inside.copied_from || id)} {inside.name}</> : "Look inside"}</span>
                        <Button size="small" icon={<CompressOutlined />} onClick={() => leave(onClose)}>Close</Button>
                    </div>}>
            {dialogs}
            <div className="tw-flex tw-flex-col tw-gap-4" data-inside={id}>
                {inside && <>
                    <div className="tw-text-sm">
                        <Tag>{inside.copied_from ? `Your copy of ${inside.copied_from}` : KIND_TITLES[kind]}</Tag>
                        <div className="tw-mt-1 tw-whitespace-pre-wrap">{inside.description}</div>
                        {inside.note && <div className="tw-mt-1 tw-text-gray-600">{inside.note}</div>}
                    </div>

                    <div className="tw-text-sm" data-used-by>
                        <b>Used by</b> {users.length ? users.map(({kind: userKind, name}) => <Tag key={userKind + name}>{name} ({userKind})</Tag>) 
                                                    : onDrawing ? "only the squad on your screen" : "nothing yet"}
                    </div>

                    {member && <InOut member={member} />}

                    {member?.kind === "part" && <PartChoice part={member} prompt={prompt} version={version} />}

                    <ol className="tw-m-0 tw-p-0 tw-list-none tw-flex tw-flex-col tw-gap-3">
                        {inside.stages.map((stage, index) => (
                            <Stage key={id + stage.name} stage={stage} number={inside.stages.length > 1 ? `${index + 1}. ` : ""} prompt={prompt}
                                    log={kind === "part" ? {partId: id, payload} : undefined}
                                    onOpenTool={(tool) => leave(() => onOpen({kind: "tool", id: tool}))}
                                    fileProps={(file) => ({text: edits[file.name], saving: busy === file.name, onSave: () => save(file), 
                                                            onChange: (text) => setEdits({...edits, [file.name]: text})})} />
                        ))}
                    </ol>
                </>}

                {error && <div role="alert" className="tw-p-2 tw-text-sm tw-text-red-600 tw-bg-red-50">{error}</div>}

                {inside && kind === "part" && <SavedTests key={id} partId={id} version={version} />}

                {inside && (inside.can_copy || inside.can_change) && 
                    <div className="tw-flex tw-flex-wrap tw-gap-2 tw-place-items-center">
                        {inside.can_copy && (copyName === null 
                            ? <Button onClick={() => leave(() => setCopyName(`My ${inside.name}`))}>Make a copy</Button>
                            : <>
                                <Input value={copyName} maxLength={60} aria-label="Name of the copy" autoFocus className="!tw-w-[240px]" 
                                        onChange={(e) => setCopyName(e.target.value)} onPressEnter={copy} />
                                <Button type="primary" loading={busy === "copy"} disabled={!copyName.trim()} onClick={copy}>Create copy</Button>
                                <Button onClick={() => setCopyName(null)}>Cancel</Button>
                            </>)}
                        {inside.can_change && 
                            <Popconfirm title={kind === "part" ? "Delete this copy? Its folder moves to library/.trash." : "Delete this tool for good?"} 
                                        okText="Delete" onConfirm={remove} disabled={used}>
                                <Button danger disabled={used} loading={busy === "delete"}>Delete</Button>
                            </Popconfirm>}
                        {inside.can_change && used && <span className="tw-text-sm tw-text-gray-600">To delete it, first take it out of what uses it.</span>}
                    </div>}
            </div>
        </Modal>
    )
}


export default LookInside
