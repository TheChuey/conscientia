import { Button, Collapse, Tag } from "antd"

import { FINISH, LEAD, exchangesFor, nodeName } from "./model"
import { CallStatus } from "./callLog"
import { dataOf, guideOf } from "./guide"
import { LEVELS } from "./levels"
import { Data, Values } from "./values"

const TASK_COLORS = {done: "green", failed: "red", timed_out: "red", cancelled: "default", incomplete: "orange"}


const Section = ({title, children}) => (
    <div className="tw-flex tw-flex-col tw-gap-1">
        <span className="tw-font-medium">{title}</span>
        {children}
    </div>
)

const Unbacked = ({facts, children}) => facts.length > 0 && 
    <div role="alert" className="tw-bg-red-50 tw-border-solid tw-border-[1px] tw-border-red-300 tw-rounded-md tw-p-2 tw-text-sm">
        <b className="tw-text-red-700">{children}</b>
        <ul className="tw-m-0 tw-pl-5">{facts.map(fact => <li key={fact}>{fact}</li>)}</ul>
    </div>


/**
 * what one task of a test run was given and what it returned
 */
export function Exchange({squad, exchange}){

    const {task_id, status, error, task, inputs, calls, replies, records, returned, task_unbacked, unbacked, data_from, folder} = exchange

    return (
        <div className="tw-flex tw-flex-col tw-gap-3 tw-border-0 tw-border-t-[1px] tw-border-solid tw-border-gray-300 tw-pt-3" 
                data-exchange={task_id}>
            <div><b>{task_id}</b> <Tag color={TASK_COLORS[status]}>{status.replace(/_/g, " ")}</Tag></div>
            {error && <div className="tw-text-red-600 tw-text-sm">{error}</div>}
            {folder && <div className="tw-text-sm tw-break-words">Folder: <code>{folder}</code></div>}

            <Section title="Task from the Lead">
                <Data>{task}</Data>
                <Unbacked facts={task_unbacked}>The Lead wrote this, but nothing it had read contains it:</Unbacked>
            </Section>

            <Section title={`Data in, from ${nodeName(squad, data_from)}`}>
                {inputs.length === 0 && <span className="tw-text-sm tw-text-gray-600">Nothing besides the task.</span>}
                {inputs.map((input, index) => <Values key={index} values={input} />)}
            </Section>

            {calls.length > 0 && 
                <Section title="Tool calls">
                    <Collapse size="small" items={calls.map(({tool, args, result, error: failed}, index) => ({
                        key: index, label: <><CallStatus error={failed} />{tool}</>,
                        children: <Values values={{parameters: args, returned: result}} />
                    }))} />
                </Section>}

            {replies.length > 0 && 
                <Section title="Model's reply">
                    {replies.map(({item, status: outcome, raw, problems}, index) => (
                        <div key={index} className="tw-text-sm">
                            <span className="tw-text-gray-600">{item}: {outcome.replace(/_/g, " ")}</span>
                            {raw && <Data>{raw}</Data>}
                            {problems.map(problem => <div key={problem} className="tw-text-red-600">{problem}</div>)}
                        </div>
                    ))}
                </Section>}

            <Section title="Data out">
                {records.length > 0 
                    ? records.map((record, index) => <Values key={index} values={record} />) 
                    : <Data>{returned}</Data>}
                <Unbacked facts={unbacked}>Not found in the data it was given:</Unbacked>
            </Section>
        </div>
    )
}

const EndOfArrow = ({title, name, data, shown=dataOf(data.kind)}) => (
    <Section title={title}>
        <div className="tw-text-sm">
            {name} <Tag className="tw-ml-1">{shown.label}</Tag>
            <div className="tw-text-gray-600">{data.description}</div>
            {shown.example && <div className="tw-text-gray-600 tw-whitespace-pre-wrap tw-break-words">Example: {shown.example}</div>}
        </div>
    </Section>
)


/**
 * one arrow: which way the data goes, what goes in and comes out, whether it works, and what a test run sent over it
 */
function ArrowPanel({squad, arrow, check, payload, finalAnswer, onRemove, onBuffer}){

    const {from, to} = arrow
    const level = LEVELS[check?.level || "unknown"]
    const exchanges = to === FINISH ? [] : exchangesFor(payload, arrow)
    const isLeadLine = from === LEAD
    const ended = to === FINISH && payload?.position === from
    const target = nodeName(squad, to)

    return (
        <div className="tw-flex tw-flex-col tw-gap-3">
            <div className="tw-text-lg tw-font-medium">{isLeadLine ? squad.lead.name : nodeName(squad, from)} → {target}</div>

            {isLeadLine && 
                <div className="tw-text-sm">The Lead writes a task for {target} and reads its result. It is a free-text task, so a 
                    small model can add things that nobody said. A test run marks those.</div>}

            {!isLeadLine && 
                <div className="tw-rounded-md tw-border-solid tw-border-[1px] tw-p-2 tw-text-sm" style={{borderColor: level.color}} 
                        data-level={check?.level}>
                    <b style={{color: level.color}}>{level.sign} {level.label}</b>
                    {check && <div>{check.message}</div>}
                    {check?.loop && <div>This arrow is part of a loop. It can repeat until a box reaches its Most runs.</div>}
                </div>}

            {check && <EndOfArrow title="Sends" name={nodeName(squad, from)} data={check.gives} 
                                    shown={squad.members[from] && guideOf(squad.members[from]).gives} />}
            {check && <EndOfArrow title="Takes" name={target} data={check.takes} 
                                    shown={squad.members[to] && guideOf(squad.members[to]).takes} />}
            {check && to !== FINISH && 
                <div className="tw-text-sm tw-text-gray-600">{target} also gets a task written by the Lead.</div>}

            {onBuffer && 
                <div className="tw-flex tw-flex-col tw-gap-1">
                    <Button onClick={onBuffer}>Put a buffer here</Button>
                    <span className="tw-text-sm tw-text-gray-600">It holds what goes this way, organized into sections, so the next box takes only what it needs.</span>
                </div>}

            {!isLeadLine && <Button danger onClick={onRemove}>Remove arrow</Button>}

            {ended && 
                <Section title="Final answer in the last test">
                    <Data>{finalAnswer}</Data>
                    <Unbacked facts={payload.final_unbacked || []}>Not found in any result of the squad:</Unbacked>
                </Section>}

            {exchanges.map(exchange => <Exchange key={exchange.task_id} squad={squad} exchange={exchange} />)}

            {exchanges.length === 0 && !ended && 
                <div className="tw-text-sm tw-text-gray-600">
                    {payload ? "Nothing went this way in the last test." : "Test the squad to see the real data that goes this way."}
                </div>}
        </div>
    )
}


export default ArrowPanel
