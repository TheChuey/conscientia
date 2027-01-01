import { Input } from "antd"

import { FolderInput } from "../squads/folderFields"
import TargetChoice from "./targetChoice"


/**
 * the settings of a panel widget. Which ones it has follows from its value
 * 
 * @param {{title?: string, placeholder?: string, before?: string, steps?: string, folder?: string, target?: string}} value
 * @param {{targetLabel: string, files: boolean, note: string}} props
 */
function PanelSettings({value, onChange, targetLabel, files, note}){

    const change = (part) => onChange({...value, ...part})
    const has = (key) => value[key] !== undefined

    const text = (key, label, placeholder) => has(key) && (
        <label className="tw-flex tw-flex-col tw-gap-1">
            <span>{label}</span>
            <Input aria-label={label} value={value[key]} placeholder={placeholder} maxLength={500} onChange={(e) => change({[key]: e.target.value})} />
        </label>
    )

    return (
        <div className="tw-flex tw-flex-col tw-gap-3 tw-text-sm">
            {text("title", "Title", "Title")}
            {text("placeholder", "Text in the empty box", "Search for")}
            {text("before", "Put in front of what is typed", "Search the web for")}
            {has("steps") && 
                <label className="tw-flex tw-flex-col tw-gap-1">
                    <span>Steps, one on each line</span>
                    <Input.TextArea aria-label="Steps" value={value.steps} autoSize={{minRows: 4, maxRows: 14}} maxLength={8000}
                                    placeholder={"Read the file and list its topics\nWrite a summary in three sentences"} 
                                    onChange={(e) => change({steps: e.target.value})} />
                </label>}
            {has("folder") && <FolderInput label="Folder" value={value.folder} placeholder="The folder set in Files" onChange={(folder) => change({folder})} />}
            {has("target") && <TargetChoice label={targetLabel} value={value.target} files={files} onChange={(target) => change({target})} />}
            {note && <span className="tw-text-gray-600">{note}</span>}
        </div>
    )
}


export default PanelSettings
