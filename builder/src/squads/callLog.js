import { useEffect, useState } from "react"

import { Collapse, Tag } from "antd"

import { request } from "./api"
import { Values } from "./values"

/**
 * if a tool call worked. A run from before this was recorded doesn't say.
 */
export const CallStatus = ({error}) => error === undefined 
    ? <Tag>Called</Tag> 
    : <Tag color={error ? "red" : "green"}>{error ? "Failed" : "Worked"}</Tag>

/**
 * the Python functions a part called in its last run, each with what it was given and what it returned
 * 
 * @param {string[]} tools - the functions this stage of the part can call
 * @param {object} [payload] - the result of the run on the screen. Without one that has the part, its last saved run is shown.
 */
function CallLog({partId, tools, payload}){

    const [last, setLast] = useState(undefined)
    const [error, setError] = useState("")

    const here = (payload?.exchanges || []).filter(({to}) => to === partId)
    const shownHere = here.length > 0

    useEffect(() => {
        if (shownHere) return
        let current = true
        setError("")
        request(`/orchestration/parts/${partId}/calls`)
            .then(({run}) => current && setLast(run)).catch(err => current && setError(err.message))
        return () => { current = false }
    }, [partId, shownHere])

    if (error) return <div role="alert" className="tw-text-sm tw-text-red-600">{error}</div>
    if (!shownHere && last === undefined) return null

    const calls = (shownHere ? here : last?.exchanges || []).flatMap(({calls}) => calls).filter(({tool}) => tools.includes(tool))
    const when = shownHere ? "in the run on your screen" 
                : last && `in its last run, ${new Date(last.started_at || last.queued_at).toLocaleString([], {dateStyle: "medium", timeStyle: "short"})}, "${last.query}"`

    return (
        <div className="tw-text-sm tw-flex tw-flex-col tw-gap-1" data-call-log>
            <div><b>Calls log</b> {when && <span className="tw-text-gray-600 tw-break-words">{when}</span>}</div>
            {!when && <div className="tw-text-gray-600">Not run yet. Run a squad with this part, and each function it calls is logged here.</div>}
            {when && !calls.length && <div className="tw-text-gray-600">It called no function.</div>}
            {calls.length > 0 && 
                <Collapse size="small" items={calls.map(({tool, args, result, error: failed}, index) => ({
                    key: index, 
                    label: <span className="tw-break-words"><CallStatus error={failed} /><code>{tool}</code>{failed && <span className="tw-text-red-600"> {failed}</span>}</span>,
                    children: <Values values={{parameters: args, returned: result}} />
                }))} />}
        </div>
    )
}


export default CallLog
