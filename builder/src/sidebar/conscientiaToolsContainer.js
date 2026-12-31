import { useEffect, useState } from "react"

import { Button, Tag } from "antd"

import FrameWorks from "../constants/frameworks"
import { SearchComponent } from "../components/inputs"
import { dragTool, fetchTools } from "../chatAgents/tools"


const ToolCard = ({tool}) => (
    <div draggable onDragStart={(e) => dragTool(e, tool.name)} data-tool={tool.name}
            className="tw-w-[240px] tw-p-3 tw-flex tw-flex-col tw-gap-1 tw-rounded-md tw-select-none tw-cursor-grab tw-bg-white
                        tw-border-solid tw-border-[1px] tw-border-gray-500 tw-shadow-md">
        <span className="tw-text-black tw-text-base tw-break-words">{tool.name}</span>
        <span className="tw-text-sm tw-text-gray-700 tw-line-clamp-4" title={tool.description}>{tool.description}</span>
        {tool.asks && <Tag color="orange" className="tw-w-fit">Asks you first</Tag>}
    </div>
)


/**
 * lists the tools that a chat agent can have, each can be dropped on one
 */
function ConscientiaToolsContainer({framework}){

    const [tools, setTools] = useState([])
    const [status, setStatus] = useState("loading")
    const [search, setSearch] = useState("")

    const load = () => {
        setStatus("loading")
        fetchTools()
            .then(found => { setTools(found); setStatus("ready") })
            .catch(() => setStatus("error"))
    }

    useEffect(load, [])

    if (framework !== FrameWorks.CUSTOMTK)
        return <div className="tw-p-4 tw-text-sm">Choose customtk at the top right to use chat agents and their tools.</div>

    const words = search.trim().toLowerCase()
    const found = tools.filter(({name, description}) => `${name} ${description}`.toLowerCase().includes(words))

    return (
        <div className="tw-w-full tw-p-2 tw-gap-2 tw-flex tw-flex-col tw-place-items-center">
            <div className="tw-text-sm">Drop a tool on a Chat agent. Its model decides when to use it.</div>
            <SearchComponent onSearch={(e) => setSearch(e.target.value)} searchValue={search} onClear={() => setSearch("")} />
            {status === "loading" && <div className="tw-text-sm">Loading tools...</div>}
            {status === "error" && 
                <div className="tw-text-sm">Could not reach Conscientia. Start it with python server.py, then reload.</div>}
            {status === "ready" && !found.length && <div className="tw-text-sm">No tool matches.</div>}
            {found.map(tool => <ToolCard key={tool.name} tool={tool} />)}
            <Button onClick={load}>Reload tools</Button>
        </div>
    )
}


export default ConscientiaToolsContainer
