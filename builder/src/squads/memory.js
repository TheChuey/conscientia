import { useCallback, useEffect, useState } from "react"

import { Button, Checkbox, Input, Modal, Popconfirm, Select, Tabs, Tag } from "antd"
import { DeleteOutlined, PushpinFilled, PushpinOutlined } from "@ant-design/icons"

import { request } from "./api"
import { Field } from "./nodePanel"
import { giveProblem } from "./model"
import { InspectButton } from "./runs"
import { Data, Values } from "./values"

const HOLD = [
    {value: 1, label: "The last run"}, {value: 3, label: "The last 3 runs"}, {value: 10, label: "The last 10 runs"}, 
    {value: 50, label: "The last 50 runs"}, {value: 0, label: "Every run"}
]
const EMPTY = {}

const when = (time) => new Date(time).toLocaleString([], {dateStyle: "short", timeStyle: "short"})

/**
 * the cards of each run, newest run first and in the order in which the boxes worked
 */
function byRun(cards){
    const runs = new Map()
    cards.forEach(card => runs.set(card.run_id, [card, ...(runs.get(card.run_id) || [])]))
    return [...runs].map(([id, found]) => ({id, cards: found, request: found[0].request, at: found[0].at}))
}

export function holding(cards){
    const runs = new Set(cards.map(card => card.run_id)).size
    return runs ? `Holding ${runs} ${runs === 1 ? "run" : "runs"}` : "Empty until a run"
}


/**
 * what the memory modules of a saved squad hold
 * 
 * @param {string} squadId - empty for a squad without modules, or one that is not saved yet
 */
export function useMemory(squadId){

    const [found, setFound] = useState({squadId: "", modules: EMPTY, error: ""})

    const refresh = useCallback(async () => {
        if (!squadId) return
        try {
            const {modules} = await request(`/squads/${squadId}/memory`)
            setFound({squadId, modules, error: ""})
        } catch (err) {
            setFound({squadId, modules: EMPTY, error: err.message})
        }
    }, [squadId])

    useEffect(() => { refresh() }, [refresh])

    const {modules, error} = found.squadId === squadId ? found : {modules: EMPTY, error: ""}

    /**
     * sends a change to Conscientia and reads the cards again
     */
    const send = async (path, body, method) => {
        await request(`/squads/${squadId}/memory${path}`, body, method)
        await refresh()
    }

    return {cardsOf: (id) => modules[id] || [], error, refresh, send}
}


/**
 * what went into one box in one run, and what came out
 */
function Card({card, act}){

    const {id, name, status, pinned, input, output} = card

    return (
        <details className="tw-rounded-md tw-bg-white tw-border-solid tw-border-[1px] tw-border-gray-300 tw-p-2 tw-text-sm" data-card={name}>
            <summary className="tw-cursor-pointer">
                <b>{name}</b> {status !== "done" && <Tag color="red">{status.replace(/_/g, " ")}</Tag>}
                {pinned && <PushpinFilled title="Pinned" />}
                <span className="tw-text-gray-600 tw-line-clamp-2 tw-break-words">Out: {output.slice(0, 200) || "nothing"}</span>
            </summary>
            <div className="tw-flex tw-flex-col tw-gap-2 tw-mt-2">
                <b>What went in</b>
                {input.map((values, index) => <Values key={index} values={values} />)}
                <b>What came out</b>
                <Data>{output}</Data>
                <div className="tw-flex tw-gap-2">
                    <Button size="small" icon={pinned ? <PushpinFilled /> : <PushpinOutlined />} title="A pinned card stays when newer runs come in, and is always given"
                            onClick={() => act(`/${id}`, {pinned: !pinned}, "PATCH")}>{pinned ? "Unpin" : "Pin"}</Button>
                    <Button size="small" danger icon={<DeleteOutlined />} onClick={() => act("/delete", {card_ids: [id]})}>Delete</Button>
                </div>
            </div>
        </details>
    )
}

/**
 * two runs side by side, box by box
 */
function Compare({runs, onClose}){

    const [chosen, setChosen] = useState([runs[1].id, runs[0].id])
    const pair = chosen.map(id => runs.find(run => run.id === id) || runs[0])
    // a box that worked more than once in a run has a row for each time
    const rows = [...new Map(pair.flatMap(({cards}) => {
        const times = {}
        return cards.map(({box, name}) => {
            times[box] = (times[box] || 0) + 1
            return [`${box} ${times[box]}`, {box, name, turn: times[box]}]
        })
    }))]
    const options = runs.map(({id, at, request: asked}) => ({value: id, label: `${when(at)}: ${asked}`}))

    return (
        <Modal title="Compare two runs" open onCancel={onClose} footer={null} width="min(1200px, 94vw)">
            <div className="tw-grid tw-grid-cols-2 tw-gap-3 tw-text-sm" data-compare>
                {chosen.map((id, side) => (
                    <Select key={side} value={id} options={options} className="tw-min-w-0" aria-label={side ? "Second run" : "First run"} 
                            onChange={(run) => setChosen(chosen.map((before, at) => at === side ? run : before))} />
                ))}
                {rows.map(([key, {box, name, turn}]) => {
                    const cards = pair.map(run => run.cards.filter(card => card.box === box)[turn - 1])
                    const same = cards[0] && cards[1] && cards[0].output === cards[1].output
                    return [
                        <div key={key} className="tw-col-span-2 tw-mt-2">
                            <b>{name}{turn > 1 && `, time ${turn}`}</b> <Tag color={same ? "green" : "orange"}>{same ? "Same output" : "Different output"}</Tag>
                        </div>,
                        ...cards.map((card, side) => (
                            <div key={`${key} ${side}`} className="tw-min-w-0 tw-flex tw-flex-col tw-gap-1">
                                {card 
                                    ? <>
                                        <details><summary className="tw-cursor-pointer">What went in</summary>
                                            {card.input.map((values, index) => <Values key={index} values={values} />)}</details>
                                        <Data>{card.output}</Data>
                                    </> 
                                    : <span className="tw-text-gray-600">It has no card in this run.</span>}
                            </div>
                        ))
                    ]
                })}
            </div>
        </Modal>
    )
}

/**
 * everything a module holds, one group for each run
 */
function Held({module, memory}){

    const {cardsOf, error, send} = memory
    const cards = cardsOf(module.id)
    const [search, setSearch] = useState("")
    const [comparing, setComparing] = useState(false)
    const [problem, setProblem] = useState("")

    const act = async (...change) => {
        setProblem("")
        try {
            await send(...change)
        } catch (err) {
            setProblem(err.message)
        }
    }

    const words = search.toLowerCase().split(/\s+/).filter(Boolean)
    const shown = cards.filter(({name, request: asked, input, output}) => {
        const text = `${name} ${asked} ${input.map(values => Object.values(values).join(" ")).join(" ")} ${output}`.toLowerCase()
        return words.every(word => text.includes(word))
    })
    const runs = byRun(cards)

    return (
        <div className="tw-flex tw-flex-col tw-gap-3" data-held>
            {(problem || error) && <div role="alert" className="tw-text-sm tw-text-red-600 tw-break-words">{problem || error}</div>}
            {!cards.length && !error && 
                <div className="tw-text-sm tw-text-gray-600">
                    {module.catch.length ? "Nothing yet. Run the squad, and each box it catches leaves a card here." 
                                            : "Nothing yet. First connect a box: drag from the dot on the box to this module."}
                </div>}

            {cards.length > 0 && 
                <div className="tw-flex tw-gap-2">
                    <Input value={search} allowClear placeholder="Search" aria-label="Search what it holds" onChange={(e) => setSearch(e.target.value)} />
                    {runs.length > 1 && <Button onClick={() => setComparing(true)}>Compare</Button>}
                </div>}
            {comparing && runs.length > 1 && <Compare runs={runs} onClose={() => setComparing(false)} />}

            {byRun(shown).map(({id, cards: found, request: asked, at}) => (
                <div key={id} className="tw-flex tw-flex-col tw-gap-1" data-run={id}>
                    <div className="tw-text-sm tw-break-words"><b>{when(at)}</b> {asked}</div>
                    {found.map(card => <Card key={card.id} card={card} act={act} />)}
                    <div className="tw-flex tw-gap-2">
                        <InspectButton runId={id} size="small" />
                        <Button size="small" danger onClick={() => act("/delete", {card_ids: found.map(card => card.id)})}>Delete</Button>
                    </div>
                </div>
            ))}
            {cards.length > 0 && !shown.length && <div className="tw-text-sm tw-text-gray-600">Nothing matches.</div>}

            {runs.length > 1 && !search && 
                <Popconfirm title="Empty this module?" description="What it holds can't be brought back." okText="Empty" okButtonProps={{danger: true}}
                            onConfirm={() => act("/delete", {card_ids: cards.map(({id}) => id)})}>
                    <Button danger size="small" className="tw-self-start">Empty it</Button>
                </Popconfirm>}
        </div>
    )
}

/**
 * the boxes a module catches, the ones it gives to, and how much it holds
 */
function Links({module, squad, onChange}){

    const toggle = (side, id, on) => onChange({[side]: on ? [...module[side], id] : module[side].filter(box => box !== id)})

    return (
        <div className="tw-flex tw-flex-col tw-gap-3 tw-text-sm">
            <Field label="Hold">
                <Select value={module.hold} onChange={(hold) => onChange({hold})} aria-label="Hold"
                        options={HOLD.some(({value}) => value === module.hold) ? HOLD : [...HOLD, {value: module.hold, label: `The last ${module.hold} runs`}]} />
            </Field>
            <div className="tw-text-gray-600"><b>Catch</b> keeps a copy of what goes into the box and what comes out. <b>Give</b> hands the newest output it holds 
                to the box, later in the same run and in the next runs.</div>
            {[squad.lead, ...Object.values(squad.members)].filter(({kind}) => kind !== "missing").map(({id, name, kind}) => {
                const problem = giveProblem(squad, module, id)
                const gives = module.give.includes(id)
                return (
                    <div key={id} data-link={name}>
                        <div className="tw-flex tw-gap-2 tw-place-items-center">
                            <span className="tw-flex-1 tw-min-w-0 tw-break-words tw-font-medium">{name}</span>
                            <Checkbox checked={module.catch.includes(id)} onChange={(e) => toggle("catch", id, e.target.checked)}>Catch</Checkbox>
                            <Checkbox checked={gives} disabled={kind === "step" && !gives} title={problem} onChange={(e) => toggle("give", id, e.target.checked)}>Give</Checkbox>
                        </div>
                        {gives && problem && <div role="alert" className="tw-text-orange-700">{problem}</div>}
                    </div>
                )
            })}
        </div>
    )
}


/**
 * one memory module: what it holds and the boxes it is connected to
 */
function MemoryPanel({module, squad, memory, tab="held", onTabChange, onChange, onRemove}){
    return (
        <div className="tw-flex tw-flex-col tw-gap-2" data-memory-panel>
            <Field label="Memory module">
                <Input value={module.name} maxLength={40} aria-label="Name of the module" onChange={(e) => onChange({name: e.target.value})} />
            </Field>
            <Tabs size="small" activeKey={tab} onChange={onTabChange} items={[
                {key: "held", label: holding(memory.cardsOf(module.id)), children: <Held module={module} memory={memory} />},
                {key: "links", label: "Connections", children: <Links module={module} squad={squad} onChange={onChange} />}
            ]} />
            <Button danger onClick={onRemove}>Remove from squad</Button>
        </div>
    )
}

/**
 * what each module did in the last run
 */
export function MemoryReport({modules, onOpen}){
    return (
        <div className="tw-text-sm tw-flex tw-flex-col tw-gap-1" data-memory-report>
            <div className="tw-font-medium">Memory</div>
            {modules.map(({id, name, caught, given, problem}) => (
                <div key={id}>
                    <b>{name}</b> {caught.length ? `caught ${caught.join(", ")}` : "caught nothing"}{given.length > 0 && ` and gave to ${given.join(", ")}`}.{" "}
                    {onOpen && <Button size="small" onClick={() => onOpen(id)}>Open</Button>}
                    {problem && <div role="alert" className="tw-text-red-600 tw-break-words">{problem}</div>}
                </div>
            ))}
        </div>
    )
}


export default MemoryPanel
