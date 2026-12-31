import { Button, Segmented, Select } from "antd"

import { useWidgetContext } from "../canvas/context/widgetContext"
import { addTool } from "../chatAgents/tools"
import { FolderInput } from "../squads/folderFields"

const READERS = ["read_file", "read_document"]


/**
 * the folder of a file manager, the widget that gets the clicked file, and the side it is fixed to
 * 
 * @param {{folder: string, feeds: string, dock: string}} value - feeds: a widget name, "auto" for the first that takes files, "" for none
 */
function FileSettings({value, onChange}){

    const {widgetRefs} = useWidgetContext()

    const takers = Object.values(widgetRefs.current).map(ref => ref.current).filter(widget => widget?.takesFiles?.())
    const names = takers.map(widget => widget.getWidgetName())
    const twice = names.find((name, index) => names.indexOf(name) !== index)

    const target = value.feeds === "auto" ? takers[0] : takers.find(widget => widget.getWidgetName() === value.feeds)
    const agent = target?.getAttrValue("agent") // a part has none, it always reads its file
    const cantRead = agent && !agent.tools.some(tool => READERS.includes(tool))

    const change = (part) => onChange({...value, ...part})
    const giveTool = () => {
        target.setAttrValue("agent", addTool(agent, READERS[0]))
        change({}) // shows this panel again
    }

    const choices = [
        {value: "auto", label: "The first agent or part that takes files"}, 
        ...[...new Set(names)].map(name => ({value: name, label: name})),
        {value: "", label: "Nothing"}
    ]

    return (
        <div className="tw-flex tw-flex-col tw-gap-3 tw-text-sm">
            <FolderInput label="Folder to show" value={value.folder} placeholder="The folder set in Files" onChange={(folder) => change({folder})} />

            <label className="tw-flex tw-flex-col tw-gap-1">
                <span>Hand the clicked file to</span>
                <Select value={value.feeds} options={choices} aria-label="Hand the clicked file to" onChange={(feeds) => change({feeds})} />
            </label>
            {value.feeds && target && <span className="tw-text-gray-600">{target.getWidgetName()} works in this folder too.</span>}
            {value.feeds && !target && 
                <span className="tw-text-orange-700">
                    {value.feeds === "auto" ? "Add a Chat agent or a file part to the window to use the clicked file."
                                            : `The window has no agent or part named ${value.feeds}.`}
                </span>}
            {twice && <span className="tw-text-orange-700">Two widgets are named {twice}. The first one gets the file, unless you rename one.</span>}
            {cantRead && 
                <div className="tw-flex tw-flex-col tw-gap-1 tw-items-start tw-text-orange-700">
                    {target.getWidgetName()} has no tool to read files.
                    <Button size="small" onClick={giveTool}>Give it read_file</Button>
                </div>}

            <div className="tw-flex tw-flex-col tw-gap-1">
                <span>Side panel</span>
                <Segmented value={value.dock} onChange={(dock) => change({dock})}
                            options={[{value: "left", label: "Left"}, {value: "right", label: "Right"}, {value: "", label: "Off"}]} />
            </div>
        </div>
    )
}


export default FileSettings
