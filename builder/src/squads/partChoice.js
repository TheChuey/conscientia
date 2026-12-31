import { useEffect, useState } from "react"

import { request } from "./api"
import { KIND_ICONS } from "./symbols"

const SIDES = {
    code: {icon: KIND_ICONS.step, label: "Code", color: "tw-text-blue-700"},
    agent: {icon: KIND_ICONS.agent, label: "Agent", color: "tw-text-purple-700"}
}

/**
 * one side of a part on one line: what code lists, or what the agent decides
 */
const Side = ({side, text, wrap}) => (
    <span className="tw-flex tw-gap-1 tw-min-w-0 tw-text-xs tw-leading-[15px]" title={`${SIDES[side].label}: ${text}`} data-side={side}>
        <span className={`tw-shrink-0 ${SIDES[side].color}`} aria-label={SIDES[side].label}>{SIDES[side].icon}</span>
        <span className={wrap ? "tw-break-words tw-min-w-0" : "tw-truncate"}>{text}</span>
    </span>
)

export const hasSides = ({codeJob, modelChoice}) => Boolean(codeJob && modelChoice)

/**
 * what code does in a part and what the agent chooses
 */
export const PartSides = ({part, wrap=false}) => (
    <span className="tw-flex tw-flex-col tw-min-w-0" data-part-sides>
        <Side side="code" text={part.codeJob} wrap={wrap} />
        <Side side="agent" text={part.modelChoice} wrap={wrap} />
    </span>
)

const Card = ({side, title, border, children}) => (
    <div className={`tw-p-2 tw-rounded-md tw-bg-white tw-border-solid tw-border-[1px] ${border}`} data-card={side}>
        <div className={SIDES[side].color}>{SIDES[side].icon} <b>{title}</b></div>
        {children}
    </div>
)

const Text = ({children}) => <pre className="tw-m-0 tw-mt-1 long-text tw-overflow-auto tw-bg-gray-100 tw-p-2 tw-whitespace-pre-wrap tw-break-words">{children}</pre>

/**
 * a part from the inside: the options code gives the agent, on the part's saved example, and the prompt the agent chooses with
 * 
 * @param {number} version - counts the saved changes, so the example is made again after each one
 */
function PartChoice({part, prompt, version=0}){

    const [example, setExample] = useState(null)
    const [error, setError] = useState("")

    useEffect(() => {
        let current = true
        setExample(null)
        setError("")
        request(`/agent-diagnostics/parts/${part.id}/example`)
            .then(found => current && setExample(found)).catch(err => current && setError(err.message))
        return () => { current = false }
    }, [part.id, version])

    return (
        <div className="tw-flex tw-flex-col tw-gap-1 tw-text-sm" data-part-choice={part.id}>
            <Card side="code" title="Code's job" border="tw-border-blue-500">
                <div>{part.codeJob || "Lists the options"}</div>
                {example?.options && <>
                    <div className="tw-mt-1 tw-text-gray-600">Example of the choices it gives the agent:</div>
                    <Text>{example.options}</Text>
                </>}
                {error && <div role="alert" className="tw-text-red-600">{error}</div>}
            </Card>
            <div className="tw-text-center tw-text-gray-600 tw-leading-5" aria-hidden>↓</div>
            <Card side="agent" title="The agent's choice" border="tw-border-purple-500">
                <div>{part.modelChoice || "Picks from the options"}</div>
                {example?.reply && 
                    <div className="tw-mt-1"><span className="tw-text-gray-600">Example answer to "{example.question}":</span> <code>{example.reply}</code></div>}
                <div className="tw-mt-1 tw-text-gray-600">Its prompt:</div>
                <Text>{prompt}</Text>
            </Card>
        </div>
    )
}


export default PartChoice
