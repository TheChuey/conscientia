import { useEffect, useRef, useState } from "react"

import { BOX_BUTTONS, KIND_ICONS, KIND_NAMES, functionIcon } from "./symbols"
import { routeArrows } from "./routes"
import { AREA, FINISH, LEAD, START, exchangesFor, flagsFor } from "./model"

const NODE = {width: 172, height: 84}
const END = {width: 84, height: 40}

export const LEVELS = {
    ok: {color: "var(--level-ok)", sign: "✓", label: "Works"},
    check: {color: "var(--level-check)", sign: "!", label: "Check"},
    break: {color: "var(--level-break)", sign: "✕", label: "Will break"},
    unknown: {color: "var(--level-unknown)", sign: "?", label: "Not checked yet"}
}

const KINDS = {
    part: "tw-border-blue-500 tw-bg-blue-50",
    step: "tw-border-orange-500 tw-bg-orange-50",
    agent: "tw-border-purple-500 tw-bg-purple-50",
    missing: "tw-border-red-500 tw-bg-red-50"
}

const STATUS = {running: "Running...", done: "Done", failed: "Failed", timed_out: "Timed out", cancelled: "Cancelled"}

export const dataLabel = (kind) => (kind || "data").replace(/_/g, " ")

const sizeOf = (id) => id === START || id === FINISH ? END : NODE

const clamp = (value, max) => Math.max(50, Math.min(max - 30, value))

/**
 * the drawing of a squad: nodes to move and connect, and arrows to click
 */
function SquadCanvas({squad, checks, payload, taskStatus, selected, showLead, onSelect, onOpen, onMove, onConnect, onDropItem}){

    const area = useRef(null)
    const gesture = useRef(null) // the node being moved or the arrow being drawn
    const [drawn, setDrawn] = useState(null) // the end of the arrow being drawn
    const frame = useRef(null)
    const [scale, setScale] = useState(1)

    // the whole squad fits the width of the screen, down to the size where boxes stay readable
    useEffect(() => {
        const observer = new ResizeObserver(([{contentRect}]) => {
            if (contentRect.width) setScale(Math.max(1, Math.min(1.6, contentRect.width / AREA.width)))
        })
        observer.observe(frame.current)
        return () => observer.disconnect()
    }, [])

    const at = (id) => ({x: squad.layout[id].x * scale, y: squad.layout[id].y * scale})

    const pointIn = ({clientX, clientY}) => {
        const {left, top} = area.current.getBoundingClientRect()
        return {x: clientX - left, y: clientY - top}
    }

    const toLayout = ({x, y}) => ({x: clamp(x / scale, AREA.width), y: clamp(y / scale, AREA.height)})

    useEffect(() => {
        const move = (event) => {
            const {current} = gesture
            if (!current) return
            const point = pointIn(event)
            if (current.type === "connect") return setDrawn(point)
            if (!current.moved && Math.hypot(point.x - current.start.x, point.y - current.start.y) < 4) return
            current.moved = true
            onMove(current.id, toLayout({x: point.x - current.offset.x, y: point.y - current.offset.y}))
        }
        const up = (event) => {
            const {current} = gesture
            gesture.current = null
            if (current?.type !== "connect") return
            setDrawn(null)
            const target = document.elementFromPoint(event.clientX, event.clientY)?.closest("[data-node]")?.dataset.node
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
        else if (id in squad.members) onSelect({type: "node", id})
        else onSelect(null)
    }

    const connect = (id) => (event) => {
        event.stopPropagation()
        gesture.current = {type: "connect", id}
        setDrawn(pointIn(event))
    }

    /**
     * what a node is, in a symbol and a name, and the buttons that open its details
     */
    const face = (id, name, kind, icon, note, buttons, select) => (
        <>
            <div className="tw-flex tw-gap-2 tw-place-items-center tw-min-w-0">
                <span className="tw-text-xl">{icon}</span>
                <span className="tw-flex tw-flex-col tw-min-w-0 tw-text-left">
                    <b className="tw-truncate" title={name}>{name}</b>
                    <span className="tw-text-xs tw-opacity-70">{kind !== "lead" && KIND_ICONS[kind]} {note}</span>
                </span>
            </div>
            <div className="tw-flex tw-gap-1 tw-mt-1">
                {buttons.map(({tab, label}) => (
                    <button key={tab} type="button" onPointerDown={(e) => e.stopPropagation()} onClick={() => onSelect({...select, tab})}
                            data-open={`${id} ${tab}`}
                            className="tw-flex-1 tw-px-1 tw-py-[1px] tw-text-xs tw-rounded tw-border-solid tw-border-[1px] tw-border-gray-400
                                        tw-bg-white tw-text-gray-800 tw-cursor-pointer hover:tw-border-blue-500 hover:tw-text-blue-600">
                        {label}
                    </button>
                ))}
            </div>
        </>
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
        return (
            <div key={id} data-node={id} onPointerDown={grab(id)} onDoubleClick={id === START || id === FINISH ? undefined : onOpen}
                    className={`tw-absolute tw-box-border tw-flex tw-flex-col tw-place-content-center tw-px-2
                                tw-border-solid tw-border-2 tw-select-none tw-cursor-move tw-touch-none tw-text-sm ${className}`}
                    style={{left: x - width / 2, top: y - height / 2, width, height}}>
                {content}
                {connectable && 
                    <span onPointerDown={connect(id)} title="Drag to another box to connect them" data-connect={id}
                            className="tw-absolute tw-right-[-9px] tw-top-1/2 tw-translate-y-[-50%] tw-w-[16px] tw-h-[16px] tw-box-border
                                        tw-rounded-full tw-bg-white tw-border-solid tw-border-2 tw-border-gray-500 tw-cursor-crosshair
                                        tw-touch-none hover:tw-bg-gray-500" />}
            </div>
        )
    }

    const isSelected = (type, from, to) => selected?.type === type && selected.from === from && selected.to === to

    const arrows = squad.edges.map(([from, to]) => {
        const check = checks.find(arrow => arrow.from === from && arrow.to === to)
        const flags = flagsFor(payload, {from, to}).length
        return {
            from, to, check, flags,
            level: LEVELS[check?.level || "unknown"],
            runs: to === FINISH ? 0 : exchangesFor(payload, {from, to}).length,
            labelWidth: (from === to ? 7 : dataLabel(check?.gives.kind).length) * 7 + (flags ? 120 : 45)
        }
    })

    const boxes = Object.fromEntries([START, FINISH, squad.lead.id, ...Object.keys(squad.members)]
                                        .map(id => [id, {...at(id), ...sizeOf(id)}]))
    // an arrow from a box to itself is a label on the box's lower edge
    const loopLabel = (id) => ({x: boxes[id].x, y: boxes[id].y + NODE.height / 2 + 12})
    const routes = routeArrows(arrows, boxes, AREA.height * scale, 
                                arrows.filter(({from, to}) => from === to).map(({from}) => ({...loopLabel(from), width: 94, height: 22})))

    // with an arrow selected the others step back
    const chosen = selected?.type === "arrow" || selected?.type === "lead-line" ? selected : null
    const faded = (from, to) => chosen && !isSelected("arrow", from, to) ? 0.25 : 1

    // the Lead's lines: all of them for the Lead, or only the one to the selected box
    const leadLines = Object.keys(squad.members).filter(id => showLead || selected?.type === "lead" || selected?.type === "lead-line" || 
                                                                (selected?.type === "node" && selected.id === id))

    const labelAt = (from, to) => from === to ? loopLabel(from) : routes.get(`${from} ${to}`).label

    const nameOf = (id) => squad.members[id]?.name || id

    return (
        <div ref={frame} className="tw-relative tw-flex-1 tw-overflow-auto tw-bg-white" onDragOver={(e) => e.preventDefault()} onDrop={drop}>
            <div ref={area} className="tw-relative" style={{width: AREA.width * scale, height: AREA.height * scale,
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
                        const line = {x1: from.x, y1: from.y + NODE.height / 2, x2: to.x, y2: to.y - NODE.height / 2}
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
                    face(squad.lead.id, squad.lead.name, "lead", functionIcon("lead"), "picks who runs next", BOX_BUTTONS.lead, {type: "lead"}), false)}

                {Object.values(squad.members).map(({id, name, kind}) => box(id, 
                    `tw-rounded-md ${KINDS[kind]} ${selected?.type === "node" && selected.id === id ? "tw-shadow-xl" : "tw-shadow-sm"}`,
                    face(id, name, kind, functionIcon(kind, id), STATUS[taskStatus[id]] || KIND_NAMES[kind], BOX_BUTTONS[kind], {type: "node", id})))}

                {arrows.map(({from, to, check, level, runs, flags}) => (
                    <button key={`${from} ${to}`} type="button" onClick={() => onSelect({type: "arrow", from, to})}
                            data-arrow={`${from} ${to}`} title={check?.message}
                            aria-label={`${nameOf(from)} to ${nameOf(to)}: ${level.label}`}
                            className={`tw-absolute tw-translate-x-[-50%] tw-translate-y-[-50%] tw-rounded-full tw-border-solid tw-border-[1px]
                                        tw-bg-white tw-text-xs tw-px-2 tw-py-[2px] tw-cursor-pointer tw-whitespace-nowrap
                                        ${isSelected("arrow", from, to) ? "tw-shadow-lg tw-font-medium" : ""}`}
                            style={{left: labelAt(from, to).x, top: labelAt(from, to).y, color: level.color, borderColor: level.color, 
                                    opacity: faded(from, to)}}>
                        {level.sign} {from === to ? "↻ again" : dataLabel(check?.gives.kind)}{runs > 1 && ` ×${runs}`}
                        {flags > 0 && <span className="tw-ml-1 tw-bg-red-600 tw-text-white tw-rounded-full tw-px-1">{flags} to check</span>}
                    </button>
                ))}
            </div>
        </div>
    )
}


export default SquadCanvas
