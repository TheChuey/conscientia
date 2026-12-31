import { useEffect, useRef, useState } from "react"

import { Button, Input, Modal, Select, Tag } from "antd"
import { ExpandOutlined } from "@ant-design/icons"

import { request } from "../squads/api"
import { FolderInput } from "../squads/folderFields"
import { addTool, draggedTool, fetchTools, hasTool } from "./tools"
import TryIt from "./tryIt"

const Section = ({label, children}) => (
    <div className="tw-flex tw-flex-col tw-gap-1">
        <span className="tw-font-medium">{label}</span>
        {children}
    </div>
)


function ToolBox({agent, tools, onChange}){

    const [over, setOver] = useState(false)
    const known = new Map(tools.map(tool => [tool.name, tool]))
    const asking = agent.tools.filter(name => known.get(name)?.asks)

    const drop = (event) => {
        setOver(false)
        const tool = draggedTool(event)
        if (!tool) return
        event.preventDefault()
        onChange(addTool(agent, tool))
    }

    return (
        <Section label="Tools">
            <div onDragOver={(e) => { if (hasTool(e)) { e.preventDefault(); setOver(true) } }}
                    onDragLeave={() => setOver(false)} onDrop={drop} data-tool-box
                    className={`tw-flex tw-flex-col tw-gap-2 tw-rounded-md tw-border-2 tw-border-dashed tw-p-2
                                ${over ? "tw-border-blue-500 tw-bg-blue-50" : "tw-border-gray-300"}`}>
                {agent.tools.length > 0 && 
                    <div className="tw-flex tw-flex-wrap tw-gap-1">
                        {agent.tools.map(name => (
                            <Tag key={name} color="blue" closable title={known.get(name)?.description} className="!tw-m-0"
                                    onClose={(e) => { e.preventDefault(); onChange({...agent, tools: agent.tools.filter(tool => tool !== name)}) }}>
                                {name}
                            </Tag>
                        ))}
                    </div>}
                <Select showSearch value={null} placeholder="Drop a tool here, or choose one" aria-label="Add a tool"
                        notFoundContent={tools.length ? "No such tool" : "Could not load the tools"}
                        options={tools.filter(({name}) => !agent.tools.includes(name)).map(({name}) => ({value: name, label: name}))}
                        onChange={(name) => onChange(addTool(agent, name))} />
            </div>
            {asking.length > 0 && 
                <span className="tw-text-sm tw-text-orange-700">You are asked before each use of {asking.join(", ")}.</span>}
        </Section>
    )
}


/**
 * the instructions, tools and other settings of a chat agent, and a place to try them
 * 
 * @param {{instructions: string, tools: string[], model: string, folder: string}} value
 */
function AgentPanel({value, widgetId, onChange}){

    // the widget takes a moment to hand a change back, and a text box that waits for it loses its cursor
    const [agent, setAgent] = useState(value)
    const sent = useRef(value)
    const [large, setLarge] = useState(false)
    const [tools, setTools] = useState([])
    const [models, setModels] = useState([])

    useEffect(() => {
        if (value === sent.current) return
        sent.current = value
        setAgent(value)
    }, [value])

    useEffect(() => {
        fetchTools().then(setTools).catch(() => setTools([]))
        request("/models").then(data => setModels(data.models)).catch(() => setModels([]))
    }, [])

    const change = (next) => {
        sent.current = next
        setAgent(next)
        onChange(next)
    }

    const addInstruction = (line) => 
        change({...agent, instructions: [agent.instructions.trimEnd(), line].filter(Boolean).join("\n")})

    const content = (
        <div className="tw-flex tw-flex-col tw-gap-4">
            <Section label="Instructions">
                <Input.TextArea value={agent.instructions} autoSize={{minRows: large ? 10 : 5, maxRows: large ? 24 : 12}} aria-label="Instructions"
                                placeholder="What the agent does, and how it should answer" 
                                onChange={(e) => change({...agent, instructions: e.target.value})} />
            </Section>
            <ToolBox agent={agent} tools={tools} onChange={change} />
            {agent.tools.length > 0 && 
                <FolderInput label="Folder for file tools" value={agent.folder} placeholder="The folder set in Files" 
                                onChange={(folder) => change({...agent, folder})} />}
            <Section label="Model">
                <Select showSearch value={agent.model} aria-label="Model" onChange={(model) => change({...agent, model})}
                        options={[{value: "", label: "Conscientia's default"}, 
                                    ...[...new Set([...models, agent.model])].filter(Boolean).map(name => ({value: name, label: name}))]} />
            </Section>
            <TryIt widgetId={widgetId} agent={agent} onAddInstruction={addInstruction} />
        </div>
    )

    if (large) return (
        <>
            <span className="tw-text-sm">Open in the large window.</span>
            <Modal open title="Agent" footer={null} width="min(900px, 90vw)" className="large-window" onCancel={() => setLarge(false)}>
                {content}
            </Modal>
        </>
    )

    return (
        <div className="tw-flex tw-flex-col tw-gap-2">
            <Button size="small" icon={<ExpandOutlined />} className="tw-self-end" onClick={() => setLarge(true)}>Open large</Button>
            {content}
        </div>
    )
}


export default AgentPanel
