import { useCallback, useEffect, useState } from "react"

import { Button, Tag } from "antd"
import { FileSearchOutlined } from "@ant-design/icons"

import { request } from "./api"

const REFRESH_MS = 3000
const CHANGED = "conscientia-runs-changed"

export const ACTIVE = ["queued", "running", "stopping"]

const STATUSES = {
    queued: ["Waiting", "gold"],
    running: ["Running", "blue"],
    stopping: ["Stopping", "orange"],
    success: ["Finished", "green"],
    completed: ["Finished", "green"],
    cancelled: ["Stopped", "default"],
    interrupted: ["Cut off by a restart", "default"],
    error: ["Failed", "red"],
    incomplete: ["Not complete", "orange"],
    nothing_found: ["Nothing found", "orange"],
    no_context_found: ["Nothing found", "orange"]
}

export function RunStatus({status}){
    const [label, color] = STATUSES[status] || [status, "default"]
    return <Tag color={color}>{label}</Tag>
}

/**
 * opens a run in Conscientia's Run Inspector, in its own browser tab. It also follows a run that is still going.
 */
export function InspectButton({runId, ...props}){
    return (
        <Button icon={<FileSearchOutlined />} href={`${CONSCIENTIA_URL}/run-inspector?run=${encodeURIComponent(runId)}`} 
                target="_blank" rel="noopener noreferrer" {...props}>Run Inspector</Button>
    )
}

/**
 * tells the list of runs that a run was started, stopped or has ended
 */
export const announceRuns = () => window.dispatchEvent(new Event(CHANGED))


/**
 * the squad runs on Conscientia. The list is read again while it is open or while a run is going.
 */
export function useRuns(open){

    const [runs, setRuns] = useState([])
    const [loaded, setLoaded] = useState(false)
    const [error, setError] = useState("")

    const active = runs.filter(({status}) => ACTIVE.includes(status)).length

    const refresh = useCallback(() => 
        request("/orchestration/runs").then(found => { setRuns(found.runs); setLoaded(true); setError("") })
                                        .catch(err => setError(err.message))
    , [])

    useEffect(() => {
        refresh()
        window.addEventListener(CHANGED, refresh)
        return () => window.removeEventListener(CHANGED, refresh)
    }, [refresh])

    useEffect(() => {
        if (!open && !active) return
        if (open) refresh()
        const timer = setInterval(refresh, REFRESH_MS)
        return () => clearInterval(timer)
    }, [open, active > 0, refresh]) // eslint-disable-line react-hooks/exhaustive-deps

    return {runs, active, loaded, error}
}
