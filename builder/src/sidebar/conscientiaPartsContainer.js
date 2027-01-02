import { useEffect, useState } from "react"

import { Button } from "antd"

import DraggableWrapper from "../components/draggable/draggable"
import PartGroups from "../components/partGroups"
import FrameWorks from "../constants/frameworks"
import { fetchConscientiaParts } from "../frameworks/customtk/conscientia/parts"


function PartCard({part}){

    const card = (
        <div className={`tw-w-[240px] tw-p-3 tw-flex tw-flex-col tw-gap-1 tw-rounded-md tw-select-none
                            tw-border-solid tw-border-[1px] tw-border-gray-500 tw-shadow-md 
                            ${part.widgetClass ? "tw-bg-white" : "tw-bg-gray-100 tw-opacity-60"}`}>
            <span className="tw-text-black tw-text-lg">{part.name}</span>
            <span className="tw-text-sm tw-text-gray-700">{part.description}</span>
            <span className="tw-text-sm tw-text-blue-600">{part.takes} → {part.gives}</span>
            {!part.widgetClass && 
                <span className="tw-text-sm tw-text-gray-600">Can't be used in a window yet</span>}
        </div>
    )

    if (!part.widgetClass) return card

    return (
        <DraggableWrapper data-container="sidebar"
                            dragElementType={part.widgetClass.widgetType}
                            dragWidgetClass={part.widgetClass}
                            className="tw-cursor-pointer tw-w-fit tw-h-fit">
            {card}
        </DraggableWrapper>
    )
}


/**
 * lists the parts of the running Conscientia server, each can be dragged to the canvas
 */
function ConscientiaPartsContainer({framework}){

    const [parts, setParts] = useState([])
    const [status, setStatus] = useState("loading")

    const load = () => {
        setStatus("loading")
        fetchConscientiaParts()
            .then(found => { setParts(found); setStatus("ready") })
            .catch(() => setStatus("error"))
    }

    useEffect(load, [])

    if (framework !== FrameWorks.CUSTOMTK)
        return <div className="tw-p-4 tw-text-sm">Choose customtk at the top right to use Conscientia parts.</div>

    return (
        <div className="tw-w-full tw-p-2 tw-gap-2 tw-flex tw-flex-col tw-place-items-center">
            {status === "loading" && <div className="tw-text-sm">Loading parts...</div>}
            {status === "error" && 
                <div className="tw-text-sm">Could not reach Conscientia. Start it with python server.py, then reload.</div>}
            {status === "ready" && 
                <PartGroups parts={parts}>
                    {(members) => (
                        <div className="tw-flex tw-flex-col tw-gap-2 tw-place-items-center">
                            {members.map(part => <PartCard key={part.id} part={part} />)}
                        </div>
                    )}
                </PartGroups>}
            <Button onClick={load}>Reload parts</Button>
        </div>
    )
}


export default ConscientiaPartsContainer
