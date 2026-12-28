import { useEffect, useRef, useState } from "react"

import { API, request } from "./api"
import { ACTIVE, announceRuns } from "./runs"

/**
 * @returns {string | null} - one line for a progress event, null for the events that only carry measurements
 */
function describe({event_type, sender, receiver, data={}}){
    if (event_type === "RUN_STARTED") return "Run started"
    if (event_type === "AGENT_MESSAGE") return `${sender === "orchestrator" ? receiver : sender}: ${data.summary}`
    if (event_type === "LEAD_DECISION") return `${sender}: ${data.action} (${data.status})`
    if (event_type === "STEP_STATUS") return `${receiver}: ${data.step} ${data.summary || data.status}`
    if (event_type === "TOOL_CALL_START") return `${sender}: tool ${data.tool_name}`
    return null
}


/**
 * runs a squad on Conscientia and follows it live, or opens a run that was started before
 */
function useSquadRun(){

    const [runId, setRunId] = useState(null) // the run in progress, "" while it starts
    const [shownId, setShownId] = useState("") // the run that is shown, also after it ended
    const [progress, setProgress] = useState([])
    const [taskStatus, setTaskStatus] = useState({}) // member id: the status of its latest task
    const [result, setResult] = useState(null)
    const [error, setError] = useState("")
    const stream = useRef(null)
    const turn = useRef(0) // goes up when another run is shown, so late replies about the one before are dropped

    useEffect(() => () => {
        turn.current++
        stream.current?.close()
    }, [])

    /**
     * lets go of the run that is shown. It keeps going on Conscientia.
     */
    const reset = () => {
        turn.current++
        stream.current?.close()
        setRunId(null)
        setShownId("")
        setProgress([])
        setTaskStatus({})
        setResult(null)
        setError("")
    }

    const add = (event) => {
        const text = describe(event)
        if (text) setProgress(lines => [...lines, {key: event.sequence, text}])
        if (event.event_type === "TASK_STATUS")
            setTaskStatus(found => ({...found, [event.data.agent_id]: event.data.status}))
    }

    const showResult = async (id, mine) => {
        try {
            const found = await request(`/orchestration/runs/${id}`)
            if (mine === turn.current) setResult(found)
        } catch (err) {
            if (mine === turn.current) setError(err.message)
        }
        if (mine === turn.current) setRunId(null)
        announceRuns()
    }

    const follow = (id, mine) => {
        setRunId(id)
        const seen = new Set() // a reconnect can repeat events
        const source = new EventSource(`${API}/orchestration/stream/${id}`)
        stream.current = source
        source.addEventListener("telemetry", ({data}) => {
            const event = JSON.parse(data)
            if (mine !== turn.current || seen.has(event.sequence)) return
            seen.add(event.sequence)
            add(event)
            if (event.event_type === "RUN_COMPLETE") {
                source.close()
                showResult(id, mine)
            }
        })
        source.addEventListener("error", () => {
            // while it is not closed, the browser is reconnecting
            if (mine !== turn.current || source.readyState !== EventSource.CLOSED) return
            setError("Lost the connection to Conscientia. The run may still be going.")
            setRunId(null)
        })
    }

    /**
     * @param {object} [parameters] - settings for this run only, such as {memory: false}
     */
    const run = async (squadId, query, parameters) => {
        reset()
        const mine = turn.current
        setRunId("")
        try {
            const {trace_id} = await request("/orchestration/run/start", {squad_id: squadId, user_query: query, parameters})
            announceRuns()
            if (mine !== turn.current) return
            setShownId(trace_id)
            follow(trace_id, mine)
        } catch (err) {
            if (mine !== turn.current) return
            setError(err.message)
            setRunId(null)
        }
    }

    /**
     * shows a run from the list of runs: live when it is still going, else as it was
     */
    const open = async ({run_id, status}) => {
        reset()
        const mine = turn.current
        setShownId(run_id)
        if (ACTIVE.includes(status)) return follow(run_id, mine)
        try {
            const {events} = await request(`/telemetry/runs/${run_id}/events`)
            if (mine !== turn.current) return
            events.forEach(add)
        } catch (err) {
            if (mine === turn.current) setError(err.message)
        }
        if (mine === turn.current && status !== "interrupted") showResult(run_id, mine)
    }

    const stop = () => request(`/orchestration/runs/${runId}/cancel`, {}).then(announceRuns).catch(err => setError(err.message))

    return {run, open, stop, reset, running: runId !== null, canStop: Boolean(runId), shownId, progress, taskStatus, result, error}
}


export default useSquadRun
