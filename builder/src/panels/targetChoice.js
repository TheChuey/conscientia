import { Button, Select } from "antd"

import { canTake } from "../buttonActions/actions"
import { useWidgetContext } from "../canvas/context/widgetContext"
import { addTool } from "../chatAgents/tools"

const READERS = ["read_file", "read_document"]


/**
 * the chat agent or part of the window that a widget works with
 * 
 * @param {string} value - a widget name, "auto" for the first that fits, "" for none
 * @param {boolean} files - only those that take files
 * @param {{value: string, label: string}[]} more - other choices
 */
function TargetChoice({label, value, onChange, files=false, more=[], children}){

    const {widgetRefs} = useWidgetContext()

    const fitting = Object.values(widgetRefs.current).map(ref => ref.current)
                        .filter(widget => files ? widget?.takesFiles?.() : canTake("conversation", widget))
    const names = fitting.map(widget => widget.getWidgetName())
    const twice = names.find((name, index) => names.indexOf(name) !== index)

    const target = value === "auto" ? fitting[0] : fitting.find(widget => widget.getWidgetName() === value)
    const agent = target?.getAttrValue("agent") // a part has none, it always reads its file
    const cantRead = files && agent && !agent.tools.some(tool => READERS.includes(tool))

    const giveTool = () => {
        target.setAttrValue("agent", addTool(agent, READERS[0]))
        onChange(value) // shows this panel again
    }

    const choices = [
        {value: "auto", label: files ? "The first agent or part that takes files" : "The first agent or part"}, 
        ...[...new Set(names)].map(name => ({value: name, label: name})),
        ...more
    ]

    return (
        <>
            <label className="tw-flex tw-flex-col tw-gap-1">
                <span>{label}</span>
                <Select value={value} options={choices} aria-label={label} onChange={onChange} />
            </label>
            {target && children?.(target.getWidgetName())}
            {value && !target && 
                <span className="tw-text-orange-700">
                    {value !== "auto" ? `The window has no agent or part named ${value}.`
                        : files ? "Add a Chat agent or a file part to the window to use the file."
                        : "Add a Chat agent or a part to the window for this widget to work with."}
                </span>}
            {twice && <span className="tw-text-orange-700">Two widgets are named {twice}. The first one is used, unless you rename one.</span>}
            {cantRead && 
                <div className="tw-flex tw-flex-col tw-gap-1 tw-items-start tw-text-orange-700">
                    {target.getWidgetName()} has no tool to read files.
                    <Button size="small" onClick={giveTool}>Give it read_file</Button>
                </div>}
        </>
    )
}


export default TargetChoice
