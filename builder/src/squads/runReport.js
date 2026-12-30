import { Button, Input } from "antd"

import { BufferReport } from "./buffer"
import { MemoryReport } from "./memory"
import { InspectButton, RunStatus } from "./runs"


/**
 * the progress and the result of the run that is shown
 */
export function RunOutcome({squadRun: {running, progress, result, error}, onOpenModule, onOpenBuffer}){
    return (
        <>
            {error && <div role="alert" className="tw-text-red-500">{error}</div>}

            {result && 
                <div>
                    <div className="tw-font-medium">
                        Result <RunStatus status={result.status} />
                    </div>
                    <div className="tw-whitespace-pre-wrap tw-break-words tw-text-sm">{result.final_answer}</div>
                    {result.result_payload?.code && 
                        <pre className="long-text tw-overflow-auto tw-bg-gray-100 tw-p-2">{result.result_payload.code}</pre>}
                    {result.result_payload?.error && 
                        <div className="tw-text-sm tw-text-red-500">{result.result_payload.error}</div>}
                </div>}

            {Array.isArray(result?.result_payload?.memory) && <MemoryReport modules={result.result_payload.memory} onOpen={onOpenModule} />}
            {Array.isArray(result?.result_payload?.buffers) && <BufferReport buffers={result.result_payload.buffers} onOpen={onOpenBuffer} />}

            {progress.length > 0 && 
                <div>
                    <div className="tw-font-medium">Progress</div>
                    {progress.map(({key, text}) => <div key={key} className="tw-text-sm">{text}</div>)}
                </div>}

            {running && !progress.length && 
                <div className="tw-text-sm tw-text-gray-600">Waiting to start. Conscientia runs one squad at a time.</div>}
        </>
    )
}


/**
 * the request box of a squad test with its Run and Stop buttons, and the progress and result below
 */
function RunReport({query, onQueryChange, onRun, disabled=false, squadRun, options, onOpenModule, onOpenBuffer}){

    const {running, canStop, stop, shownId} = squadRun

    return (
        <div className="tw-flex tw-flex-col tw-gap-3">
            <Input.TextArea rows={2} value={query} placeholder="What should the squad do?" aria-label="Request"
                            onChange={(e) => onQueryChange(e.target.value)} />
            <div className="tw-flex tw-gap-2 tw-place-items-center">
                <Button type="primary" onClick={onRun} loading={running} disabled={disabled || !query.trim()}>Run</Button>
                {canStop && <Button danger onClick={stop}>Stop</Button>}
                {shownId && <InspectButton runId={shownId} />}
                {options}
            </div>

            <RunOutcome squadRun={squadRun} onOpenModule={onOpenModule} onOpenBuffer={onOpenBuffer} />
        </div>
    )
}


export default RunReport
