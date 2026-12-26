import { useCallback, useEffect, useState } from "react"

import { Button, Input, Select, Tag } from "antd"
import { ReloadOutlined } from "@ant-design/icons"

import { request } from "./api"
import { FolderInput } from "./folderFields"

const INDEXING = ["queued", "running", "pausing", "stopping"]
const JOB_NAMES = {queued: "Starting", running: "Indexing", pausing: "Pausing", stopping: "Stopping", paused: "Paused", 
                    awaiting_decision: "Needs a choice in RAG Manager", completed_with_errors: "Finished with errors", 
                    completed_with_skips: "Finished, some files skipped", failed: "Failed", unavailable: "Folder not found"}

const post = (path) => request(path, undefined, "POST")

const count = (number, word) => `${Number(number) || 0} ${word}${Number(number) === 1 ? "" : "s"}`

export const usesKnowledge = ({id, tools}) => id === "rag-retriever" || tools.some(tool => tool.includes("knowledge"))


/**
 * RAG-Memory, reached through Conscientia: if it is running, its branches and its indexing job
 */
export function useKnowledge(){

    const [connection, setConnection] = useState(null)
    const [branches, setBranches] = useState([])
    const [job, setJob] = useState({})
    const [error, setError] = useState("")

    const refresh = useCallback(async () => {
        try {
            const found = await request("/rag/connection")
            // asking for the branches would start RAG-Memory, so that is only done when it runs already
            // The job is read first: when it has just ended, the counts read after it are the new ones.
            const scan = found.connected ? await request("/rag/scan") : {}
            const {bases} = found.connected ? await request("/rag/bases") : {bases: []}
            setConnection(found)
            setBranches(bases)
            setJob(scan || {})
            setError("")
        } catch (err) {
            setError(err.message)
        }
    }, [])

    useEffect(() => { refresh() }, [refresh])

    const indexing = INDEXING.includes(job.status)
    useEffect(() => {
        if (!indexing) return
        const timer = setInterval(refresh, 3000)
        return () => clearInterval(timer)
    }, [indexing, refresh])

    const start = async () => {
        await post("/rag/service/start")
        await refresh()
    }

    return {connection, connected: Boolean(connection?.connected), branches: branches.filter(({active}) => active !== false), job, error, refresh, start}
}

/**
 * a button for something that RAG-Memory does. It waits for it and shows why it failed.
 */
function ActionButton({action, children, ...props}){

    const [busy, setBusy] = useState(false)
    const [error, setError] = useState("")

    const run = async () => {
        setBusy(true)
        setError("")
        try {
            await action()
        } catch (err) {
            setError(err.message)
        }
        setBusy(false)
    }

    return (
        <>
            <Button size="small" {...props} loading={busy} onClick={run}>{children}</Button>
            {error && <div role="alert" className="tw-w-full tw-text-red-600 tw-break-words">{error}</div>}
        </>
    )
}

const StartButton = ({knowledge}) => knowledge.connection?.can_control && <ActionButton type="primary" action={knowledge.start}>Start RAG</ActionButton>

/**
 * the branch a squad searches
 */
export function BranchSelect({value, knowledge, onChange}){

    const {branches, connected} = knowledge
    const usual = branches.find(({selected}) => selected)
    const known = !value || branches.some(({id}) => String(id) === value)

    return (
        <Select value={value} onChange={onChange} aria-label="Knowledge branch" options={[
            {value: "", label: `The default branch${usual ? ` (${usual.name})` : ""}`},
            ...branches.map(({id, name, documents}) => ({value: String(id), label: `${name} (${count(documents, "document")})`})),
            ...(known ? [] : [{value, label: connected ? `Missing branch ${value}` : value}])
        ]} />
    )
}

/**
 * says why the boxes of a squad that search the knowledge base would find nothing
 */
export function KnowledgeWarning({squad, knowledge}){

    const {connection, connected, branches} = knowledge
    const boxes = Object.values(squad.members).filter(usesKnowledge)
    if (!connection || !boxes.length) return null

    const branch = branches.find(({id, selected}) => squad.knowledgeBranch ? String(id) === squad.knowledgeBranch : selected)
    const problem = !connected ? connection.problem || "RAG-Memory is not running."
                    : !branch ? (squad.knowledgeBranch ? "The knowledge branch of this squad no longer exists. Choose another one." 
                                                        : "RAG-Memory has no default branch. Choose one for this squad.")
                    : !branch.documents ? `The knowledge branch ${branch.name} has no indexed documents.` : ""

    return problem && 
        <div className="tw-p-2 tw-text-sm tw-bg-orange-50 tw-flex tw-flex-wrap tw-gap-2 tw-place-items-center" data-knowledge-warning>
            {boxes.map(({name}) => name).join(", ")} will find nothing. {problem}
            {!connected && <StartButton knowledge={knowledge} />}
        </div>
}

/**
 * looks something up in a branch, the way a squad does, without a model
 */
function TrySearch({branches}){

    const [branch, setBranch] = useState("")
    const [query, setQuery] = useState("")
    const [results, setResults] = useState(null)

    const search = async () => {
        setResults(null)
        setResults((await request("/rag/search", {query, top_k: 5, document_path: "", base_id: branch})).results)
    }

    return (
        <div className="tw-flex tw-flex-col tw-gap-2" data-try-search>
            <b>Try a search</b>
            <BranchSelect value={branch} knowledge={{branches, connected: true}} onChange={setBranch} />
            <Input value={query} placeholder="What to look for" aria-label="What to look for" onChange={(e) => setQuery(e.target.value)} />
            <div><ActionButton action={search} disabled={!query.trim()}>Search</ActionButton></div>
            {results?.length === 0 && <div>Nothing found.</div>}
            {results?.map(({path, content, score}, index) => (
                <div key={index} className="tw-bg-gray-100 tw-p-2 tw-text-xs tw-break-words">
                    <b>{path}</b> {typeof score === "number" && <span className="tw-text-gray-600">match {score.toFixed(2)}</span>}
                    <div className="tw-line-clamp-4">{content}</div>
                </div>
            ))}
        </div>
    )
}

function AddBranch({onAdded}){

    const [name, setName] = useState("")
    const [path, setPath] = useState("")

    const add = async () => {
        const {id} = await request("/rag/bases", {name: name.trim(), path: path.trim()})
        await post(`/rag/reindex?base_id=${encodeURIComponent(id)}`)
        setName("")
        setPath("")
        await onAdded()
    }

    return (
        <details>
            <summary className="tw-cursor-pointer">Add a folder of documents</summary>
            <div className="tw-flex tw-flex-col tw-gap-2 tw-mt-2">
                <Input value={name} placeholder="Name of the branch" aria-label="Name of the branch" onChange={(e) => setName(e.target.value)} />
                <FolderInput label="Folder to index" value={path} placeholder="C:\Documents\Knowledge" onChange={setPath} />
                <div className="tw-text-gray-600">RAG-Memory makes a new branch the default one.</div>
                <div><ActionButton type="primary" action={add} disabled={!name.trim() || !path.trim()}>Add and index</ActionButton></div>
            </div>
        </details>
    )
}

/**
 * the RAG tab: RAG-Memory's state, its branches and a search
 */
function KnowledgePanel({knowledge}){

    const {connection, connected, branches, job, error, refresh} = knowledge

    return (
        <div className="tw-flex tw-flex-col tw-gap-3 tw-text-sm" data-knowledge>
            <div className="tw-flex tw-flex-wrap tw-gap-2 tw-place-items-center">
                <b>RAG-Memory</b>
                {connection && <Tag color={connected ? "green" : "red"} className="tw-m-0">{connected ? "running" : "off"}</Tag>}
                <Button size="small" type="text" icon={<ReloadOutlined />} title="Refresh" aria-label="Refresh" onClick={refresh} />
                {connection && <div className="tw-w-full tw-text-xs tw-text-gray-600 tw-break-all">{connection.health?.home || connection.target.folder || connection.target.url}</div>}
                {connection?.problem && <div role="alert" className="tw-text-red-600 tw-break-words">{connection.problem}</div>}
                {connection && !connected && <StartButton knowledge={knowledge} />}
                {connection?.can_control && <ActionButton action={() => post("/rag/manager/open")}>RAG Manager</ActionButton>}
            </div>
            {error && <div role="alert" className="tw-text-red-600">{error}</div>}

            {connected && <>
                <div className="tw-flex tw-flex-col tw-gap-2">
                    <b>Branches</b>
                    {branches.length === 0 && <div>No branches yet. Add a folder below.</div>}
                    {branches.map(({id, name, path, documents, selected, exists}) => {
                        const state = job.base_id === id && JOB_NAMES[job.status]
                        return (
                            <div key={id} title={path} data-branch={name}
                                    className="tw-p-2 tw-rounded-md tw-bg-white tw-border-solid tw-border-[1px] tw-border-gray-300 tw-flex tw-flex-col tw-gap-1">
                                <div className="tw-break-words">{name} {selected && <Tag color="blue">default</Tag>}</div>
                                <div className="tw-text-xs tw-text-gray-600">{count(documents, "document")}{state && `. ${state}`}</div>
                                {exists === false 
                                    ? <div className="tw-text-xs tw-text-orange-700">Its folder is not there any more.</div>
                                    : <div><ActionButton disabled={INDEXING.includes(job.status)} title="Read new and changed files in its folder"
                                                action={async () => { await post(`/rag/reindex?base_id=${encodeURIComponent(id)}`); await refresh() }}>Index</ActionButton></div>}
                            </div>
                        )
                    })}
                    <AddBranch onAdded={refresh} />
                </div>
                {branches.length > 0 && <TrySearch branches={branches} />}
            </>}
        </div>
    )
}


export default KnowledgePanel
