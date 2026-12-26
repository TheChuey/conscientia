import { useEffect, useRef, useState } from "react"

import { API, request } from "./api"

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
 * runs a squad on Conscientia and follows it live
 */
function useSquadRun(){

    const [runId, setRunId] = useState(null) // the run in progress, "" while it starts
    const [progress, setProgress] = useState([])
    const [taskStatus, setTaskStatus] = useState({}) // member id: the status of its latest task
    const [result, setResult] = useState(null)
    const [error, setError] = useState("")
    const stream = useRef(null)

    useEffect(() => () => stream.current?.close(), [])

    const reset = () => {
        setProgress([])
        setTaskStatus({})
        setResult(null)
        setError("")
    }

    const finish = async (id) => {
        stream.current?.close()
        try {
            setResult(await request(`/orchestration/runs/${id}`))
        } catch (err) {
            setError(err.message)
        }
        setRunId(null)
    }

    const run = async (squadId, query) => {
        reset()
        setRunId("")
        try {
            const {trace_id} = await request("/orchestration/run/start", {squad_id: squadId, user_query: query})
            setRunId(trace_id)

            const seen = new Set() // a reconnect can repeat events
            stream.current = new EventSource(`${API}/orchestration/stream/${trace_id}`)
            stream.current.addEventListener("telemetry", ({data}) => {
                const event = JSON.parse(data)
                if (seen.has(event.sequence)) return
                seen.add(event.sequence)

                const text = describe(event)
                if (text) setProgress(lines => [...lines, {key: event.sequence, text}])
                if (event.event_type === "TASK_STATUS")
                    setTaskStatus(found => ({...found, [event.data.agent_id]: event.data.status}))
                if (event.event_type === "RUN_COMPLETE") finish(trace_id)
            })
            stream.current.addEventListener("error", () => {
                if (stream.current.readyState !== EventSource.CLOSED) return // the browser is reconnecting
                setError("Lost the connection to Conscientia. The run may still be going.")
                setRunId(null)
            })
        } catch (err) {
            setError(err.message)
            setRunId(null)
        }
    }

    const stop = () => request(`/orchestration/runs/${runId}/cancel`, {}).catch(err => setError(err.message))

    return {run, stop, reset, running: runId !== null, canStop: Boolean(runId), progress, taskStatus, result, error}
}


export default useSquadRun
