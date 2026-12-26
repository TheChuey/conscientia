import { Button, Input, Tag } from "antd"


/**
 * the request box of a squad test with its Run and Stop buttons, and the progress and result below
 */
function RunReport({query, onQueryChange, onRun, disabled=false, squadRun}){

    const {running, canStop, stop, progress, result, error} = squadRun

    return (
        <div className="tw-flex tw-flex-col tw-gap-3">
            <Input.TextArea rows={2} value={query} placeholder="What should the squad do?" aria-label="Request"
                            onChange={(e) => onQueryChange(e.target.value)} />
            <div className="tw-flex tw-gap-2">
                <Button type="primary" onClick={onRun} loading={running} disabled={disabled || !query.trim()}>Run</Button>
                {canStop && <Button danger onClick={stop}>Stop</Button>}
            </div>

            {error && <div role="alert" className="tw-text-red-500">{error}</div>}

            {result && 
                <div>
                    <div className="tw-font-medium">
                        Result <Tag color={result.status === "success" ? "green" : "red"}>{result.status}</Tag>
                    </div>
                    <div className="tw-whitespace-pre-wrap tw-break-words tw-text-sm">{result.final_answer}</div>
                    {result.result_payload?.code && 
                        <pre className="tw-overflow-auto tw-bg-gray-100 tw-p-2 tw-text-xs">{result.result_payload.code}</pre>}
                    {result.result_payload?.error && 
                        <div className="tw-text-sm tw-text-red-500">{result.result_payload.error}</div>}
                </div>}

            {progress.length > 0 && 
                <div>
                    <div className="tw-font-medium">Progress</div>
                    {progress.map(({key, text}) => <div key={key} className="tw-text-sm">{text}</div>)}
                </div>}
        </div>
    )
}


export default RunReport
