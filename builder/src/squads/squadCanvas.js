import { useEffect, useRef, useState } from "react"

import { dataLabel, guideOf } from "./guide"
import { DataLine } from "./inOut"
import { LEVELS } from "./levels"
import { BOX_BUTTONS, KIND_ICONS, KIND_NAMES, KIND_NOTES, functionIcon } from "./symbols"
import { PartSides, hasSides } from "./partChoice"
import { bufferHolding } from "./buffer"
import { holding } from "./memory"
import { routeArrows } from "./routes"
import { AREA, FINISH, LEAD, START, bufferArrows, checksOf, exchangesFor, flagsFor, isBuffer, isModule, nodeName } from "./model"

const NODE = {width: 196, height: 150}
const LEAD_BOX = {width: 172, height: 84}
const END = {width: 84, height: 40}
const MODULE = {width: 172, height: 64}

const KINDS = {
    part: "tw-border-blue-500 tw-bg-blue-50",
    step: "tw-border-orange-500 tw-bg-orange-50",
    agent: "tw-border-purple-500 tw-bg-purple-50",
    missing: "tw-border-red-500 tw-bg-red-50"
}

const STATUS = {running: "Running...", done: "Done", failed: "Failed", timed_out: "Timed out", cancelled: "Cancelled"}

const clamp = (value, max) => Math.max(50, Math.min(max - 30, value))

/**
 * the drawing of a squad: nodes to move and connect, and arrows to click
 */
function SquadCanvas({squad, memory, buffered, checks, payload, taskStatus, selected, showLead, onSelect, onOpen, onMove, onConnect, onTryConnect, onDropItem, onPrompt}){

    const area = useRef(null)
    const gesture = useRef(null) // the node being moved or the arrow being drawn
    const [drawn, setDrawn] = useState(null) // the end of the arrow being drawn
    const [fits, setFits] = useState(null) // while an arrow is drawn: how well each box can take it, by id
    const [over, setOver] = useState(null) // the box the arrow is held over
    const frame = useRef(null)
    const [scale, setScale] = useState(1)

    // the whole squad fits the width of the screen, down to the size where boxes stay readable
    useEffect(() => {
        const observer = new ResizeObserver(([{contentRect}]) => {
            if (contentRect.width) setScale(Math.max(1.1, Math.min(1.6, contentRect.width / AREA.width)))
        })
        observer.observe(frame.current)
        return () => observer.disconnect()
    }, [])

    // the boxes are taller than the ones the positions were made for
    const scaleY = Math.max(1.35, scale)

    const sizeOf = (id) => id === START || id === FINISH ? END : id === squad.lead.id ? LEAD_BOX : isModule(id) || isBuffer(id) ? MODULE : NODE

    const at = (id) => ({x: squad.layout[id].x * scale, y: squad.layout[id].y * scaleY})

    const pointIn = ({clientX, clientY}) => {
        const {left, top} = area.current.getBoundingClientRect()
        return {x: clientX - left, y: clientY - top}
    }

    const toLayout = ({x, y}) => ({x: clamp(x / scale, AREA.width), y: clamp(y / scaleY, AREA.height)})

    const nodeAt = ({clientX, clientY}) => document.elementFromPoint(clientX, clientY)?.closest("[data-node]")?.dataset.node

    useEffect(() => {
        const move = (event) => {
            const {current} = gesture
            if (!current) return
            const point = pointIn(event)
            if (current.type === "connect") {
                setOver(nodeAt(event))
                // the drawing moves along when the arrow is held at its edge
                const {left, right} = frame.current.getBoundingClientRect()
                if (event.clientX > right - 30) frame.current.scrollLeft += 20
                if (event.clientX < left + 30) frame.current.scrollLeft -= 20
                return setDrawn(point)
            }
            if (!current.moved && Math.hypot(point.x - current.start.x, point.y - current.start.y) < 4) return
            current.moved = true
            onMove(current.id, toLayout({x: point.x - current.offset.x, y: point.y - current.offset.y}))
        }
        const up = (event) => {
            const {current} = gesture
            gesture.current = null
            if (current?.type !== "connect") return
            setDrawn(null)
            setFits(null)
            setOver(null)
            const target = nodeAt(event)
            if (target) onConnect(current.id, target)
        }
        window.addEventListener("pointermove", move)
        window.addEventListener("pointerup", up)
        return () => {
            window.removeEventListener("pointermove", move)
            window.removeEventListener("pointerup", up)
        }
    })

    const grab = (id) => (event) => {
        const start = pointIn(event)
        gesture.current = {type: "move", id, start, offset: {x: start.x - at(id).x, y: start.y - at(id).y}}
        if (id === squad.lead.id) onSelect({type: "lead"})
        else if (isModule(id)) onSelect({type: "memory", id})
        else if (isBuffer(id)) onSelect({type: "buffer", id})
        else if (id in squad.members) onSelect({type: "node", id})
        else onSelect(null)
    }

    const connect = (id) => (event) => {
        event.stopPropagation()
        gesture.current = {type: "connect", id}
        setDrawn(pointIn(event))
        onTryConnect(id).then(found => {
            // the arrow can be let go before the answer is here
            if (gesture.current?.type === "connect" && gesture.current.id === id) setFits(found)
        })
    }

    /**
     * the name of the Lead and the buttons that open its details
     */
    const leadFace = ({id, name}) => (
        <>
            <div className="tw-flex tw-gap-2 tw-place-items-center tw-min-w-0">
                <span className="tw-text-xl">{functionIcon("lead")}</span>
                <span className="tw-flex tw-flex-col tw-min-w-0 tw-text-left">
                    <b className="tw-truncate" title={name}>{name}</b>
                    <span className="tw-text-xs tw-opacity-70">picks who runs next</span>
                </span>
            </div>
            <div className="tw-flex tw-gap-1 tw-mt-1">
                {BOX_BUTTONS.lead.map(({tab, label}) => (
                    <button key={tab} type="button" onPointerDown={(e) => e.stopPropagation()} onClick={() => onSelect({type: "lead", tab})}
                            data-open={`${id} ${tab}`}
                            className="tw-flex-1 tw-px-1 tw-py-[1px] tw-text-xs tw-rounded tw-border-solid tw-border-[1px] tw-border-gray-400
                                        tw-bg-white tw-text-gray-800 tw-cursor-pointer hover:tw-border-blue-500 hover:tw-text-blue-600">
                        {label}
                    </button>
                ))}
            </div>
        </>
    )

    /**
     * the face of a part, step or agent: its name, what it does, what goes in and what comes out
     */
    const memberFace = (member) => {
        const {id, name, kind} = member
        const {takes, does, gives} = guideOf(member)
        const [first] = BOX_BUTTONS[kind]
        const open = (tab, content, className) => (
            <button key={tab} type="button" onPointerDown={(e) => e.stopPropagation()} onClick={() => tab === "prompt" ? onPrompt(id) : onSelect({type: "node", id, tab})} data-open={`${id} ${tab}`}
                    className={`tw-border-solid tw-border-[1px] tw-border-gray-300 tw-bg-white tw-text-gray-800 tw-rounded tw-cursor-pointer
                                hover:tw-border-blue-500 ${className}`}>
                {content}
            </button>
        )
        return (
            <div className="tw-flex tw-flex-col tw-gap-1 tw-min-w-0">
                <div className="tw-flex tw-gap-1.5 tw-place-items-center tw-min-w-0">
                    <span className="tw-text-lg tw-leading-none" title={KIND_NAMES[kind]}>{functionIcon(kind, id)}</span>
                    <b className="tw-truncate tw-flex-1" title={name}>{name}</b>
                    {first && open(first.tab, first.label, "tw-shrink-0 tw-px-1 tw-text-[11px]")}
                </div>
                {kind !== "missing" && 
                    <span className="tw-text-[11px] tw-leading-none tw-text-gray-700" data-kind={kind}>
                        {KIND_ICONS[kind]} <b>{KIND_NAMES[kind]}</b>: {KIND_NOTES[kind]}
                    </span>}
                {hasSides(member) && !STATUS[taskStatus[id]] 
                    ? <PartSides part={member} />
                    : <span className="tw-text-xs tw-leading-tight tw-h-[30px] tw-line-clamp-2" title={does}>
                        {STATUS[taskStatus[id]] ? <b>{STATUS[taskStatus[id]]}</b> : kind === "missing" ? KIND_NAMES.missing : does || "Does what its prompt says"}
                    </span>}
                {kind !== "missing" && open("in", <DataLine side="In" label={takes.label} />, "tw-px-0.5 tw-py-[1px]")}
                {kind !== "missing" && open("out", <DataLine side="Out" label={gives.label} />, "tw-px-0.5 tw-py-[1px]")}
            </div>
        )
    }

    const moduleFace = ({id, name}) => (
        <div className="tw-flex tw-gap-2 tw-place-items-center tw-min-w-0">
            <span className="tw-text-xl" style={{color: "var(--memory)"}}>{functionIcon("memory")}</span>
            <span className="tw-flex tw-flex-col tw-min-w-0">
                <b className="tw-truncate" title={name}>{name}</b>
                <span className="tw-text-xs tw-text-gray-700" data-holding>{holding(memory.cardsOf(id))}</span>
            </span>
        </div>
    )

    const bufferFace = ({id, name}) => (
        <div className="tw-flex tw-gap-2 tw-place-items-center tw-min-w-0">
            <span className="tw-text-xl" style={{color: "var(--buffer)"}}>{functionIcon("buffer")}</span>
            <span className="tw-flex tw-flex-col tw-min-w-0">
                <b className="tw-truncate" title={name}>{name}</b>
                <span className="tw-text-xs tw-text-gray-700" data-buffer-holding>{bufferHolding(buffered.sectionsOf(id))}</span>
            </span>
        </div>
    )

    const openWithKeyboard = (selection) => (event) => {
        if (event.key === "Enter" || event.key === " ") {
            event.preventDefault()
            onSelect(selection)
        }
    }

    const drop = (event) => {
        event.preventDefault()
        const item = event.dataTransfer.getData("application/x-conscientia")
        if (!item) return
        const target = event.target.closest("[data-node]")?.dataset.node
        onDropItem(JSON.parse(item), toLayout(pointIn(event)), target)
    }

    const box = (id, className, content, connectable=true) => {
        const {width, height} = sizeOf(id)
        const {x, y} = at(id)
        const fit = fits?.[id]
        return (
            <div key={id} data-node={id} onPointerDown={grab(id)} onDoubleClick={id === START || id === FINISH ? undefined : onOpen}
                    className={`tw-absolute tw-box-border tw-flex tw-flex-col tw-place-content-center tw-px-2
                                tw-border-solid tw-border-2 tw-select-none tw-cursor-move tw-touch-none tw-text-sm ${className}`}
                    style={{left: x - width / 2, top: y - height / 2, width, height, 
                            ...(fit && {boxShadow: `0 0 0 ${over === id ? 6 : 3}px ${LEVELS[fit.level].color}`})}}>
                {content}
                {fit && 
                    <b className="tw-absolute tw-left-1/2 tw-top-[-13px] tw-translate-x-[-50%] tw-z-10 tw-whitespace-nowrap tw-rounded-full tw-bg-white tw-px-2 
                                    tw-text-xs tw-leading-5 tw-border-solid tw-border-[1px] tw-pointer-events-none" 
                            style={{color: LEVELS[fit.level].color, borderColor: LEVELS[fit.level].color}} data-fit={fit.level}>
                        {LEVELS[fit.level].sign} {LEVELS[fit.level].fit}
                    </b>}
                {connectable && 
                    <span onPointerDown={connect(id)} title="Drag to another box to connect them" data-connect={id}
                            className="tw-absolute tw-right-[-9px] tw-top-1/2 tw-translate-y-[-50%] tw-w-[16px] tw-h-[16px] tw-box-border
                                        tw-rounded-full tw-bg-white tw-border-solid tw-border-2 tw-border-gray-500 tw-cursor-crosshair
                                        tw-touch-none hover:tw-bg-gray-500" />}
            </div>
        )
    }

    const isSelected = (type, from, to) => selected?.type === type && selected.from === from && selected.to === to

    const labelOf = (from, check) => isBuffer(from) ? "sections" : squad.members[from] && squad.members[from].kind !== "missing" ? guideOf(squad.members[from]).gives.label : dataLabel(check?.gives.kind)

    const arrows = [...squad.edges, ...bufferArrows(squad.buffers)].map(([from, to]) => {
        const found = checksOf(squad, checks, {from, to})
        const check = ["break", "check", "ok"].map(level => found.find(arrow => arrow.level === level)).find(Boolean)
        const flags = flagsFor(payload, {from, to}, squad.buffers).length
        return {
            from, to, check, flags,
            level: LEVELS[check?.level || "unknown"],
            runs: to === FINISH ? 0 : exchangesFor(payload, {from, to}, squad.buffers).length,
            labelWidth: (from === to ? 7 : labelOf(from, check).length) * 7 + (flags ? 120 : 45)
        }
    })

    const boxes = Object.fromEntries([START, FINISH, squad.lead.id, ...Object.keys(squad.members), ...squad.buffers.map(({id}) => id)]
                                        .map(id => [id, {...at(id), ...sizeOf(id)}]))
    // an arrow from a box to itself is a label on the box's lower edge
    const loopLabel = (id) => ({x: boxes[id].x, y: boxes[id].y + NODE.height / 2 + 12})
    const routes = routeArrows(arrows, boxes, AREA.height * scaleY, 
                                arrows.filter(({from, to}) => from === to).map(({from}) => ({...loopLabel(from), width: 94, height: 22})))

    // with an arrow selected the others step back
    const chosen = selected?.type === "arrow" || selected?.type === "lead-line" ? selected : null
    const faded = (from, to) => chosen && !isSelected("arrow", from, to) ? 0.25 : 1

    // the Lead's lines: all of them for the Lead, or only the one to the selected box
    const leadLines = Object.keys(squad.members).filter(id => showLead || selected?.type === "lead" || selected?.type === "lead-line" || 
                                                                (selected?.type === "node" && selected.id === id))

    // a connection to a memory module is not a step of the run, so it has no direction: a soft band that ends in a badge on its box
    const memoryLines = squad.memories.filter(({box: id}) => id in boxes).map(module => {
        const id = module.box, from = {...at(module.id), ...MODULE}, to = boxes[id]
        const beside = Math.abs(from.y - to.y) < (from.height + to.height) / 2 // next to each other: from side to side
        const side = Math.sign(to.x - from.x), way = Math.sign(to.y - from.y)
        return {id, module, line: beside 
            ? {x1: from.x + side * from.width / 2, y1: from.y, x2: to.x - side * to.width / 2, y2: to.y - (side < 0 ? 26 : 0)} // clear of the dot that draws arrows
            : {x1: from.x, y1: from.y + way * from.height / 2, x2: to.x, y2: to.y - way * to.height / 2}}
    })

    const isModuleSelected = ({id}) => selected?.type === "memory" && selected.id === id

    const labelAt = (from, to) => from === to ? loopLabel(from) : routes.get(`${from} ${to}`).label

    const nameOf = (id) => id === squad.lead.id || isModule(id) || isBuffer(id) ? nodeName(squad, id) : squad.members[id]?.name || id

    return (
        <div className="tw-relative tw-flex-1 tw-min-h-0 tw-flex">
        {drawn && gesture.current?.type === "connect" && 
            <div className="tw-absolute tw-z-20 tw-top-2 tw-left-1/2 tw-translate-x-[-50%] tw-w-[min(560px,90%)] tw-p-2 tw-text-sm tw-text-center tw-rounded-md 
                            tw-bg-white tw-shadow-lg tw-border-solid tw-border-[1px] tw-border-gray-300 tw-pointer-events-none" data-connect-help>
                <b>{isModule(gesture.current.id) ? `Connect ${nameOf(gesture.current.id)} to a box.` 
                        : gesture.current.id === squad.lead.id ? "Connect the Lead to a memory module."
                        : `${nameOf(gesture.current.id)} sends ${labelOf(gesture.current.id, {gives: {kind: "request"}})}.`}</b>
                <div>{fits?.[over]?.message || "Let go on a box marked ✓."}</div>
            </div>}
        <div ref={frame} className="tw-relative tw-flex-1 tw-overflow-auto tw-bg-white" onDragOver={(e) => e.preventDefault()} onDrop={drop}>
            <div ref={area} className="tw-relative" style={{width: AREA.width * scale, height: AREA.height * scaleY,
                        backgroundImage: "radial-gradient(var(--squad-dot) 1px, transparent 1px)", backgroundSize: "20px 20px"}}
                    onPointerDown={(e) => { if (e.target === area.current) onSelect(null) }}>

                <svg className="tw-absolute tw-inset-0 tw-pointer-events-none" width="100%" height="100%">
                    <defs>
                        {Object.entries(LEVELS).map(([level, {color}]) => (
                            <marker key={level} id={`arrow-${level}`} viewBox="0 0 10 10" refX="9" refY="5" 
                                    markerWidth="13" markerHeight="13" markerUnits="userSpaceOnUse" orient="auto">
                                <path d="M 0 0 L 10 5 L 0 10 z" fill={color} />
                            </marker>
                        ))}
                    </defs>

                    {leadLines.map(id => {
                        const from = at(squad.lead.id), to = at(id)
                        const line = {x1: from.x, y1: from.y + LEAD_BOX.height / 2, x2: to.x, y2: to.y - NODE.height / 2}
                        const active = isSelected("lead-line", LEAD, id)
                        const select = {type: "lead-line", from: LEAD, to: id}
                        return (
                            <g key={id} role="button" tabIndex={0} aria-label={`Lead's task for ${nameOf(id)}`}
                                data-lead-line={id} className="tw-pointer-events-auto tw-cursor-pointer"
                                onClick={() => onSelect(select)} onKeyDown={openWithKeyboard(select)}>
                                <line {...line} stroke="transparent" strokeWidth={14} />
                                <line {...line} stroke={active ? "var(--lead-line-active)" : "var(--lead-line)"} strokeWidth={active ? 3 : 1.5} 
                                        strokeDasharray="6 5" />
                            </g>
                        )
                    })}

                    {memoryLines.map(({id, module, line}) => (
                        <g key={`${module.id} ${id}`} opacity={chosen ? 0.25 : 1} className="tw-pointer-events-auto tw-cursor-pointer" data-memory-line={id}
                            onClick={() => onSelect({type: "memory", id: module.id, tab: "links"})}>
                            <line {...line} stroke="var(--memory)" strokeOpacity={isModuleSelected(module) ? 0.4 : 0.2} strokeWidth={12} strokeLinecap="round" />
                            <line {...line} stroke="var(--memory)" strokeWidth={1.5} />
                        </g>
                    ))}

                    {arrows.filter(({from, to}) => from !== to).map(({from, to, check, level}) => (
                        <g key={`${from} ${to}`} className="tw-pointer-events-auto tw-cursor-pointer" 
                            opacity={faded(from, to)} onClick={() => onSelect({type: "arrow", from, to})}>
                            <path d={routes.get(`${from} ${to}`).path} fill="none" stroke="transparent" strokeWidth={18} />
                            <path d={routes.get(`${from} ${to}`).path} fill="none" stroke={level.color} strokeWidth={isSelected("arrow", from, to) ? 4 : 2} 
                                    markerEnd={`url(#arrow-${check?.level || "unknown"})`} />
                        </g>
                    ))}

                    {drawn && gesture.current?.type === "connect" && 
                        <line x1={at(gesture.current.id).x + sizeOf(gesture.current.id).width / 2} y1={at(gesture.current.id).y} 
                                x2={drawn.x} y2={drawn.y} stroke="var(--level-unknown)" strokeWidth={2} strokeDasharray="4 4" />}
                </svg>

                {box(START, "tw-rounded-full tw-border-gray-500 tw-bg-gray-100 tw-font-medium tw-text-center", START)}
                {box(FINISH, "tw-rounded-full tw-border-gray-500 tw-bg-gray-100 tw-font-medium tw-text-center", FINISH, false)}
                {box(squad.lead.id, `tw-rounded-md tw-border-gray-700 tw-bg-gray-800 tw-text-white 
                                    ${selected?.type === "lead" ? "tw-shadow-xl" : ""}`, 
                    leadFace(squad.lead), squad.memories.length > 0)}

                {squad.memories.map(module => box(module.id, `tw-rounded-md tw-border-[color:var(--memory)] tw-bg-[color:var(--memory-tint)] 
                                                    ${isModuleSelected(module) ? "tw-shadow-xl" : "tw-shadow-sm"}`, moduleFace(module)))}

                {squad.buffers.map(buffer => box(buffer.id, `tw-rounded-md tw-border-[color:var(--buffer)] tw-bg-[color:var(--buffer-tint)] 
                                                    ${selected?.type === "buffer" && selected.id === buffer.id ? "tw-shadow-xl" : "tw-shadow-sm"}`, bufferFace(buffer)))}

                {Object.values(squad.members).map((member) => box(member.id, 
                    `tw-rounded-md ${KINDS[member.kind]} ${selected?.type === "node" && selected.id === member.id ? "tw-shadow-xl" : "tw-shadow-sm"}`,
                    memberFace(member)))}

                {memoryLines.map(({id, module, line: {x2, y2}}) => (
                    <button key={`${module.id} ${id}`} type="button" onClick={() => onSelect({type: "memory", id: module.id, tab: "links"})} data-memory-badge={id}
                            title={`${nameOf(id)} has memory: ${module.name}`} aria-label={`${nameOf(id)} has memory: ${module.name}`}
                            className="tw-absolute tw-translate-x-[-50%] tw-translate-y-[-50%] tw-w-6 tw-h-6 tw-p-0 tw-flex tw-place-items-center tw-place-content-center 
                                        tw-rounded-full tw-border-solid tw-border-2 tw-border-[color:var(--memory)] tw-bg-[color:var(--memory-tint)] tw-text-sm tw-cursor-pointer"
                            style={{left: x2, top: y2, color: "var(--memory)", opacity: chosen ? 0.25 : 1}}>
                        {functionIcon("memory")}
                    </button>
                ))}

                {arrows.map(({from, to, check, level, runs, flags}) => (
                    <button key={`${from} ${to}`} type="button" onClick={() => onSelect({type: "arrow", from, to})}
                            data-arrow={`${from} ${to}`} title={check?.message}
                            aria-label={`${nameOf(from)} to ${nameOf(to)}: ${level.label}`}
                            className={`tw-absolute tw-translate-x-[-50%] tw-translate-y-[-50%] tw-rounded-full tw-border-solid tw-border-[1px]
                                        tw-bg-white tw-text-xs tw-px-2 tw-py-[2px] tw-cursor-pointer tw-whitespace-nowrap
                                        ${isSelected("arrow", from, to) ? "tw-shadow-lg tw-font-medium" : ""}`}
                            style={{left: labelAt(from, to).x, top: labelAt(from, to).y, color: level.color, borderColor: level.color, 
                                    opacity: faded(from, to)}}>
                        {level.sign} {from === to ? "↻ again" : labelOf(from, check)}{runs > 1 && ` ×${runs}`}
                        {flags > 0 && <span className="tw-ml-1 tw-bg-red-600 tw-text-white tw-rounded-full tw-px-1">{flags} to check</span>}
                    </button>
                ))}
            </div>
        </div>
        </div>
    )
}


export default SquadCanvas
