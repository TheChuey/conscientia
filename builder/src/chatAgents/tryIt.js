import { useState } from "react"

import { Button, Input } from "antd"

import { describeCall } from "./tools"
import useTurn from "./useTurn"

const FAILED = {failed: "It failed: ", stopped: "Stopped. "}

// the last two outcomes of each widget, so that they are still there after another widget was selected
const outcomes = new Map()

function Outcome({title, outcome}){
    const {message, state, reply, error, tools_used: used, tools_left_out: leftOut} = outcome

    return (
        <div className="tw-flex tw-flex-col tw-gap-1 tw-rounded-md tw-bg-gray-100 tw-p-2 tw-text-sm">
            <span className="tw-font-medium">{title}</span>
            <span className="tw-text-gray-600 tw-break-words">You: {message}</span>
            {used.length > 0 && <span className="tw-text-gray-600 tw-break-words">Used {used.map(describeCall).join(", ")}</span>}
            <div className={`long-text tw-overflow-y-auto tw-whitespace-pre-wrap tw-break-words ${state === "failed" ? "tw-text-red-600" : ""}`}>
                {(FAILED[state] || "") + (reply || error)}
            </div>
            {leftOut.length > 0 && 
                <span className="tw-text-orange-700">This model did not get {leftOut.join(", ")}. It takes fewer tools, or the tool is gone.</span>}
        </div>
    )
}

const Question = ({question, onAnswer}) => (
    <div role="alert" className="tw-flex tw-flex-col tw-gap-2 tw-rounded-md tw-bg-orange-50 tw-p-2 tw-text-sm">
        <span className="tw-font-medium">Allow the agent to use {question.tool}?</span>
        <div className="long-text tw-overflow-y-auto tw-whitespace-pre-wrap tw-break-words">
            {Object.entries(question.args).map(([name, value]) => `${name}: ${typeof value === "string" ? value : JSON.stringify(value)}`).join("\n")}
        </div>
        <div className="tw-flex tw-gap-2">
            <Button size="small" type="primary" onClick={() => onAnswer(true)}>Allow</Button>
            <Button size="small" onClick={() => onAnswer(false)}>Don't allow</Button>
        </div>
    </div>
)


/**
 * runs the agent on one message and shows what came out, next to what came out before the last change
 */
function TryIt({widgetId, agent, onAddInstruction}){

    const [text, setText] = useState(outcomes.get(widgetId)?.latest.message || "")
    const [shown, setShown] = useState(outcomes.get(widgetId))
    const {turn, run, stop, answer} = useTurn()

    const start = async () => {
        const message = text.trim()
        const settings = JSON.stringify(agent)
        const ended = await run({...agent, message})
        if (!ended) return
        const last = outcomes.get(widgetId)
        const next = {
            latest: {...ended, message, settings},
            before: last && last.latest.settings !== settings ? last.latest : last?.before
        }
        outcomes.set(widgetId, next)
        setShown(next)
    }

    const changed = shown && shown.latest.settings !== JSON.stringify(agent)

    return (
        <div className="tw-flex tw-flex-col tw-gap-2">
            <span className="tw-font-medium">Try it</span>
            <Input.TextArea value={text} autoSize={{minRows: 1, maxRows: 6}} aria-label="Message to try" placeholder="Type a message for the agent" 
                            onChange={(e) => setText(e.target.value)} />
            <div className="tw-flex tw-flex-wrap tw-gap-2">
                {turn 
                    ? <Button danger onClick={stop} disabled={!turn.id}>Stop</Button> 
                    : <Button type="primary" onClick={start} disabled={!text.trim()}>Run</Button>}
                <Button onClick={() => onAddInstruction(text.trim())} disabled={!text.trim()}>Add to instructions</Button>
            </div>
            <span className="tw-text-xs tw-text-gray-600">Each run starts a new conversation. Use Preview to chat.</span>

            {turn?.state === "running" && 
                <span role="status" className="tw-text-sm">{turn.activity ? `Using ${turn.activity}...` : "Working..."}</span>}
            {turn?.question && <Question question={turn.question} onAnswer={answer} />}

            {shown && <Outcome title={changed ? "Outcome before this change" : "Outcome with these instructions"} outcome={shown.latest} />}
            {shown?.before && !changed && <Outcome title="Before your last change" outcome={shown.before} />}
        </div>
    )
}


export default TryIt
