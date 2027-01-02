import { useEffect, useState } from "react"

import { Button, Checkbox, Input, InputNumber, Select, Tabs, Tag } from "antd"

import { request } from "./api"
import FolderFields from "./folderFields"
import { usesKnowledge } from "./knowledge"
import { Values } from "./values"
import { lastExchange } from "./model"
import { dataLabel } from "./guide"
import PartChoice from "./partChoice"
import InOut from "./inOut"
import { KIND_NAMES, KIND_NOTES, functionIcon } from "./symbols"


export const Field = ({label, children}) => (
    <label className="tw-flex tw-flex-col tw-gap-1 tw-text-sm">
        <span className="tw-font-medium">{label}</span>
        {children}
    </label>
)

const Contract = ({label, contract}) => (
    <div className="tw-text-sm">
        <span className="tw-font-medium">{label}</span> <Tag>{dataLabel(contract.kind)}</Tag>
        <div className="tw-text-gray-600">{contract.description}</div>
    </div>
)


/**
 * runs one part by itself on typed input
 */
function PartTest({part, folder="", knowledgeBranch}){

    const [question, setQuestion] = useState("")
    const [input, setInput] = useState("")
    const [result, setResult] = useState(null)
    const [error, setError] = useState("")
    const [running, setRunning] = useState(false)

    const {kind} = part.takes
    const needsInput = kind !== "query"

    const run = async () => {
        setRunning(true)
        setResult(null)
        setError("")
        try {
            // File Finder reads its folder from "path"
            const field = kind === "file_path" ? "path" : kind
            setResult(await request(`/agent-diagnostics/parts/${part.id}/try`, 
                                    {question, folder, input: {
                                        ...(needsInput && input && {[field]: input}), 
                                        ...(usesKnowledge(part) && knowledgeBranch && {knowledge_branch_id: knowledgeBranch})
                                    }}))
        } catch (err) {
            setError(err.message)
        }
        setRunning(false)
    }

    return (
        <div className="tw-flex tw-flex-col tw-gap-2">
            <span className="tw-font-medium">Test this part</span>
            <Input value={question} placeholder="Question" aria-label="Question" onChange={(e) => setQuestion(e.target.value)} />
            {needsInput && 
                <Input value={input} placeholder={part.takes.description} aria-label="Input" onChange={(e) => setInput(e.target.value)} />}
            <Button onClick={run} loading={running} disabled={!question.trim()}>Run part</Button>
            {error && <div role="alert" className="tw-text-red-500 tw-text-sm">{error}</div>}
            {result && 
                <div className="tw-text-sm">
                    <Tag color={result.status === "success" ? "green" : "red"}>{result.status.replace(/_/g, " ")}</Tag>
                    {result.problems.map(problem => <div key={problem}>{problem}</div>)}
                    <pre className="long-text tw-overflow-auto tw-bg-gray-100 tw-p-2 tw-whitespace-pre-wrap">
                        {JSON.stringify(result.deliverable, null, 2)}
                    </pre>
                </div>}
        </div>
    )
}

/**
 * the prompt and settings of an agent that the user writes
 */
const AgentFields = ({agent, tools, onChange}) => (
    <>
        <Field label="Name">
            <Input value={agent.name} onChange={(e) => onChange({name: e.target.value})} />
        </Field>
        <Field label="Prompt">
            <Input.TextArea rows={8} className="long-input" value={agent.prompt || ""} onChange={(e) => onChange({prompt: e.target.value})} />
        </Field>
        <Field label="Model">
            <Input value={agent.model} placeholder="Conscientia's default" onChange={(e) => onChange({model: e.target.value})} />
        </Field>
        <Field label="Tools">
            <Select mode="multiple" value={agent.tools} onChange={(chosen) => onChange({tools: chosen})} 
                    options={tools.map(({name}) => ({value: name, label: name}))} placeholder="No tools" />
        </Field>
    </>
)

/**
 * the Python a step runs
 */
function StepCode({id}){

    const [files, setFiles] = useState([])
    const [error, setError] = useState("")

    useEffect(() => {
        request(`/conscientia-steps/${id}/code`).then(code => setFiles(code.files)).catch(err => setError(err.message))
    }, [id])

    if (error) return <div role="alert" className="tw-text-red-500 tw-text-sm">{error}</div>

    return files.map(({path, code}) => (
        <div key={path}>
            <div className="tw-text-sm tw-font-medium tw-break-words">{path}</div>
            <pre className="long-text long-code tw-overflow-auto tw-bg-gray-100 tw-p-2">{code}</pre>
        </div>
    ))
}

const TASK = {name: "task", description: "What the Lead asks it to do."}

/**
 * @returns {{name: string, description: string}[]} - the parameters a member's code is called with
 */
function parametersOf({kind, takes, tools}){
    if (kind === "part") {
        const question = {name: "question", description: "The task the Lead writes."}
        return [{name: takes.kind, description: takes.description}, question]
    }
    if (kind === "step" && takes) return [{name: takes.kind, description: takes.description}, TASK, 
                                            {name: "request", description: "The user's request."}]
    if (kind === "step") return [TASK, {name: "work_text", description: "The latest result of an agent or part."}, 
                                    {name: "request", description: "The user's request."}]
    return [TASK, {name: "previous_result", description: "The result of the member before it."}, 
            ...(tools.length ? [{name: "tools", description: tools.join(", ")}] : [])]
}

const LastTest = ({values}) => values.length > 0 && 
    <div className="tw-flex tw-flex-col tw-gap-2">
        <span className="tw-font-medium">In the last test</span>
        {values.map((value, index) => <Values key={index} values={value} />)}
    </div>


/**
 * one box of the squad: its prompt or code, its parameters and what it returns
 */
function NodePanel({node, squad, checks, items, knowledgeBranch, folderUse, folderProblems, folderWarning, prompt, tools, payload, tab, onTabChange, onChange, onLook, onRemove}){

    const {id, kind, settings} = node
    const last = lastExchange(payload, id)
    const first = kind === "step" ? "code" : "prompt"

    const about = {
        prompt: kind === "agent" 
            ? <AgentFields agent={node} tools={tools} onChange={onChange} />
            : <PartChoice part={node} prompt={prompt} />,
        code: <StepCode id={id} />,
        in: (
            <>
                {parametersOf(node).map(({name, description}) => (
                    <div key={name} className="tw-text-sm">
                        <code className="tw-text-blue-700">{name}</code>
                        <div className="tw-text-gray-600">{description}</div>
                    </div>
                ))}
                {kind === "part" && 
                    <div className="tw-text-sm"><span className="tw-font-medium">Its tools</span> {node.tools.join(", ")}</div>}
                {last && <LastTest values={[{task: last.task}, ...last.inputs]} />}
            </>
        ),
        out: (
            <>
                {node.gives 
                    ? <Contract label="Returns" contract={node.gives} /> 
                    : <div className="tw-text-sm">Returns {kind === "step" ? "the step's message, or its new version of the text." : "its reply as free text."}</div>}
                {last && <LastTest values={last.records.length ? last.records : [{returned: last.returned}]} />}
            </>
        )
    }

    const page = (key, label) => ({key, label, children: <div className="tw-flex tw-flex-col tw-gap-3">{about[key]}</div>})

    return (
        <div className="tw-flex tw-flex-col tw-gap-3">
            <div>
                <div className="tw-text-lg tw-font-medium">{functionIcon(kind, id)} {node.name}</div>
                <div className="tw-text-sm tw-text-gray-600">{kind === "missing" ? node.description : `${KIND_NAMES[kind]}: ${KIND_NOTES[kind]}`}</div>
            </div>

            {kind !== "missing" && <InOut member={node} squad={squad} checks={checks} items={items} />}

            {kind === "part" && node.takes.kind === "urls" &&
                <>
                    <Field label="Your web addresses">
                        <Input.TextArea autoSize={{minRows: 3, maxRows: 12}} maxLength={20000} value={settings.urls ?? ""}
                                        placeholder={"https://data.gov - free, no login\nhttps://example.org/report"}
                                        onChange={(event) => onChange({settings: {...settings, urls: event.target.value}})} />
                        <span className="tw-text-xs tw-text-gray-600">
                            One on each line, with a note if you like. Used only when no addresses come in from a buffer or the box before it.
                        </span>
                    </Field>
                    <Field label="Requirements">
                        <Input.TextArea autoSize={{minRows: 2, maxRows: 8}} maxLength={2000} value={settings.requirements ?? ""}
                                        placeholder={"Made by an official organization\nAbout the United States"}
                                        onChange={(event) => onChange({settings: {...settings, requirements: event.target.value}})} />
                        <span className="tw-text-xs tw-text-gray-600">
                            One on each line. Only pages that meet all of them come out.
                        </span>
                    </Field>
                    <div className="tw-flex tw-flex-col tw-gap-1 tw-text-sm">
                        <span className="tw-font-medium">Leave out pages that</span>
                        <Checkbox.Group className="tw-flex tw-flex-col tw-gap-1" value={settings.page_checks ?? ["free", "readable"]}
                                        options={[{value: "free", label: "ask for a payment or a login"}, 
                                                    {value: "readable", label: "can't be opened or have almost no text"}]}
                                        onChange={(page_checks) => onChange({settings: {...settings, page_checks}})} />
                    </div>
                </>}

            {(kind === "part" || kind === "step") && <Button onClick={() => onLook({kind, id})}>Look inside</Button>}

            {kind !== "missing" && 
                <Tabs size="small" activeKey={tab || first} onChange={onTabChange} 
                        items={[page(first, first === "code" ? "Code" : "Prompt"), page("in", "In"), page("out", "Out")]} />}

            {folderUse.uses.length > 0 &&
                <FolderFields settings={settings} {...folderUse} problems={folderProblems}
                                onChange={(update) => onChange({settings: {...settings, ...update}})} />}

            {id === "read-document" &&
                <Field label="Most files to read">
                    <InputNumber min={1} max={25} value={settings.max_files ?? 5}
                                    onChange={(max_files) => onChange({settings: {...settings, max_files: max_files ?? 5}})} />
                </Field>}

            {folderWarning &&
                <div role="status" className="tw-text-sm tw-text-orange-700 tw-break-words">{folderWarning}</div>}

            <Field label="Most runs">
                <InputNumber min={1} max={20} value={settings.max_calls ?? 3}
                                onChange={(max_calls) => onChange({settings: {...settings, max_calls: max_calls ?? 3}})} />
            </Field>

            {kind === "step" &&
                <Field label="Chars into next agent's context">
                    <InputNumber min={500} max={100000} step={500} value={settings.context_chars ?? node.contextDefault ?? 3000}
                                    onChange={(v) => onChange({settings: {...settings, context_chars: v ?? node.contextDefault}})} />
                    <span className="tw-text-xs tw-text-gray-600">How much of this step's output the next agent is shown, to measure its context. Default {node.contextDefault ?? 3000}.</span>
                </Field>}

            {kind === "part" && <PartTest key={id} part={node} folder={settings.folder} knowledgeBranch={knowledgeBranch} />}

            <Button danger onClick={onRemove}>Remove from squad</Button>
        </div>
    )
}


export default NodePanel
