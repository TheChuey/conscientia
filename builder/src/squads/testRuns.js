import { useState } from "react"

import { Badge, Button, Drawer, Empty, Input, Modal, Select, message } from "antd"
import { DeleteOutlined, HistoryOutlined, PartitionOutlined, RedoOutlined, StopOutlined } from "@ant-design/icons"

import { request } from "./api"
import { RunOutcome } from "./runReport"
import { ACTIVE, InspectButton, RunStatus, announceRuns, useRuns } from "./runs"
import useSquadRun from "./useSquadRun"

const LISTED_QUERY_LENGTH = 300 // where Conscientia cuts the request in its list of runs

const SHOWN = [
    {value: "all", label: "All runs"},
    {value: "active", label: "Waiting and running"},
    {value: "ended", label: "Ended"}
]

const time = (iso) => iso ? new Date(iso).toLocaleString([], {dateStyle: "medium", timeStyle: "short"}) : ""

function duration({started_at, finished_at}){
    if (!started_at || !finished_at) return ""
    const seconds = Math.max(0, Math.round((new Date(finished_at) - new Date(started_at)) / 1000))
    return seconds < 60 ? `${seconds} s` : `${Math.floor(seconds / 60)} min ${seconds % 60} s`
}


/**
 * the button for the list of test runs, and its window: start, follow, stop, repeat, inspect and delete runs of any squad
 * 
 * @param {(run: object) => void} onShowOnDrawing - opens the squad of a run with the data that went over its arrows
 */
function TestRuns({squads, squadId, onShowOnDrawing}){

    const [open, setOpen] = useState(false)
    const [selectedId, setSelectedId] = useState("")
    const [squadFilter, setSquadFilter] = useState("")
    const [shown, setShown] = useState("all")
    const [newSquad, setNewSquad] = useState(null) // the open squad, until another one is chosen here
    const [query, setQuery] = useState("")
    const [starting, setStarting] = useState(false)
    const {runs, active, loaded, error} = useRuns(open)
    const squadRun = useSquadRun()
    const [notify, notices] = message.useMessage()
    const [modal, dialogs] = Modal.useModal()

    const selected = runs.find(({run_id}) => run_id === selectedId)
    const isActive = selected && ACTIVE.includes(selected.status)
    const listed = runs.filter(run => (!squadFilter || run.squad_id === squadFilter)
                                        && (shown === "all" || (shown === "active") === ACTIVE.includes(run.status)))
    const listedEnded = listed.filter(({status}) => !ACTIVE.includes(status))
    const squadNames = Object.fromEntries(runs.map(({squad_id, squad_name}) => [squad_id, squad_name]))
    const startSquad = [newSquad, squadId].find(id => squads.some(squad => squad.id === id))

    const select = (run) => {
        setSelectedId(run.run_id)
        squadRun.open(run)
    }

    const close = () => {
        setOpen(false)
        setSelectedId("")
        squadRun.reset()
    }

    /**
     * @param {Promise<{trace_id: string}>} started
     */
    const showStarted = async (started) => {
        setStarting(true)
        try {
            const {trace_id} = await started
            setSquadFilter("")
            setShown("all")
            select({run_id: trace_id, status: "queued"})
            announceRuns()
            return true
        } catch (err) {
            notify.error(err.message)
        } finally {
            setStarting(false)
        }
    }

    const start = async () => {
        if (await showStarted(request("/orchestration/run/start", {squad_id: startSquad, user_query: query}))) setQuery("")
    }

    const stop = ({run_id}) => request(`/orchestration/runs/${run_id}/cancel`, {})
                                    .then(announceRuns).catch(err => notify.error(err.message))

    /**
     * @param {object[]} ended - runs that are not waiting or running
     */
    const remove = (ended) => modal.confirm({
        title: ended.length === 1 ? `Delete this run of ${ended[0].squad_name}?` : `Delete ${ended.length} runs?`,
        content: "The result, progress and scratchpad notes are deleted and can't be brought back. Files the squad saved are kept.",
        okText: "Delete",
        okButtonProps: {danger: true},
        onOk: async () => {
            try {
                const {deleted, active: kept, failed} = await request("/orchestration/runs/delete", {run_ids: ended.map(({run_id}) => run_id)})
                if (deleted.includes(selectedId)) {
                    setSelectedId("")
                    squadRun.reset()
                }
                if (kept.length + failed.length) notify.warning(`${kept.length + failed.length} could not be deleted. Try again in a moment.`)
            } catch (err) {
                notify.error(err.message)
            }
            announceRuns()
        }
    })

    const showOnDrawing = () => {
        // the list has only the start of a long request, which must not be run as if it was the whole one
        const whole = squadRun.result?.query || (selected.query.length < LISTED_QUERY_LENGTH ? selected.query : "")
        close()
        onShowOnDrawing({...selected, query: whole})
    }

    return (
        <>
            <Badge count={active} size="small" title={`${active} waiting or running`}>
                <Button icon={<HistoryOutlined />} onClick={() => setOpen(true)}>Test runs</Button>
            </Badge>

            <Drawer title="Test runs" open={open} onClose={close} width="min(1200px, 96vw)" styles={{body: {padding: 0}}}>
                {notices}
                {dialogs}
                <div className="pane tw-h-full tw-flex tw-flex-col">
                    <div className="tw-shrink-0 tw-flex tw-gap-2 tw-p-3 tw-place-items-start tw-border-0 tw-border-b-[1px] tw-border-solid tw-border-gray-300">
                        <Select aria-label="Squad to test" className="tw-w-[210px]" placeholder="Choose a squad" value={startSquad}
                                options={squads.map(({id, name}) => ({value: id, label: name}))} onChange={setNewSquad} />
                        <Input.TextArea autoSize={{minRows: 1, maxRows: 5}} className="tw-flex-1" value={query} aria-label="Request for a new run"
                                        placeholder="What should the squad do?" onChange={(e) => setQuery(e.target.value)} />
                        <Button type="primary" onClick={start} loading={starting} disabled={!startSquad || !query.trim()}>Start run</Button>
                    </div>

                    {error && <div role="alert" className="tw-p-3 tw-text-red-500">{error}</div>}

                    <div className="tw-flex-1 tw-min-h-0 tw-flex">
                        <div className="tw-w-[400px] tw-shrink-0 tw-flex tw-flex-col tw-border-0 tw-border-r-[1px] tw-border-solid tw-border-gray-300">
                            <div className="tw-flex tw-gap-2 tw-p-3">
                                <Select aria-label="Show runs of" className="tw-flex-1 tw-min-w-0" value={squadFilter} onChange={setSquadFilter}
                                        options={[{value: "", label: "All squads"}, ...Object.entries(squadNames).map(([value, label]) => ({value, label}))]} />
                                <Select aria-label="Show" className="tw-flex-1 tw-min-w-0" value={shown} options={SHOWN} onChange={setShown} />
                            </div>
                            <div className="tw-flex tw-justify-between tw-place-items-center tw-px-3 tw-pb-2 tw-text-sm tw-text-gray-600">
                                {listed.length} {listed.length === 1 ? "run" : "runs"}
                                <Button danger size="small" icon={<DeleteOutlined />} disabled={!listedEnded.length} onClick={() => remove(listedEnded)}>
                                    {squadFilter || shown !== "all" ? "Delete all shown" : "Delete all"}</Button>
                            </div>
                            <div className="tw-flex-1 tw-min-h-0 tw-overflow-y-auto tw-px-3 tw-pb-3 tw-flex tw-flex-col tw-gap-2" data-runs>
                                {listed.map(run => (
                                    <div key={run.run_id} className="tw-relative tw-shrink-0">
                                        <button type="button" onClick={() => select(run)} aria-pressed={run.run_id === selectedId}
                                                className={`tw-shrink-0 tw-w-full tw-text-left tw-p-2 tw-rounded-md tw-border-solid tw-border-[1px] tw-text-black tw-cursor-pointer
                                                            hover:tw-border-blue-500 ${run.run_id === selectedId ? "tw-border-blue-500 tw-bg-blue-50" : "tw-border-gray-300 tw-bg-white"}`}>
                                            <span className="tw-flex tw-justify-between tw-gap-2">
                                                <b className="tw-truncate">{run.squad_name}</b>
                                                <span className="tw-shrink-0"><RunStatus status={run.status} /></span>
                                            </span>
                                            <span className="tw-block tw-truncate tw-text-sm">{run.query}</span>
                                            <span className="tw-block tw-text-[13px] tw-text-gray-600">
                                                {[time(run.queued_at || run.started_at || run.finished_at), duration(run)].filter(Boolean).join(" · ")}
                                            </span>
                                        </button>
                                        {!ACTIVE.includes(run.status) && 
                                            <Button type="text" danger size="small" icon={<DeleteOutlined />} className="!tw-absolute tw-bottom-1 tw-right-1"
                                                title="Delete this run" aria-label={`Delete the run ${run.query}`} onClick={() => remove([run])} />}
                                    </div>
                                ))}
                                {loaded && !listed.length && 
                                    <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={runs.length ? "No runs match" : "No squad has been run yet"} />}
                            </div>
                        </div>

                        <div className="tw-flex-1 tw-min-w-0 tw-overflow-y-auto tw-p-4 tw-flex tw-flex-col tw-gap-3" data-run-detail>
                            {selected 
                                ? <>
                                    <div className="tw-flex tw-flex-wrap tw-gap-2">
                                        {isActive 
                                            ? <Button danger icon={<StopOutlined />} disabled={selected.status === "stopping"} onClick={() => stop(selected)}>Stop</Button>
                                            : <Button icon={<RedoOutlined />} loading={starting} disabled={!selected.squad_exists}
                                                        onClick={() => showStarted(request(`/orchestration/runs/${selected.run_id}/again`, {}))}>Run again</Button>}
                                        <InspectButton runId={selected.run_id} />
                                        <Button icon={<PartitionOutlined />} disabled={!selected.squad_exists}
                                                onClick={showOnDrawing}>Show on the drawing</Button>
                                        {!isActive && <Button danger icon={<DeleteOutlined />} onClick={() => remove([selected])}>Delete</Button>}
                                    </div>
                                    {!selected.squad_exists && 
                                        <div className="tw-text-sm tw-text-gray-600">This squad was deleted, so it can't be run or drawn.</div>}
                                    <div>
                                        <div className="tw-font-medium">Request</div>
                                        <div className="tw-whitespace-pre-wrap tw-break-words tw-text-sm">{squadRun.result?.query || selected.query}</div>
                                    </div>
                                    <RunOutcome squadRun={squadRun} />
                                </> 
                                : <span className="tw-text-gray-600">Click a run to see it here. Conscientia runs one squad at a time, so the others wait for their turn.</span>}
                        </div>
                    </div>
                </div>
            </Drawer>
        </>
    )
}


export default TestRuns
