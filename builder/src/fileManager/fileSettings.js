import { Segmented } from "antd"

import TargetChoice from "../panels/targetChoice"
import { FolderInput } from "../squads/folderFields"


/**
 * the folder of a file manager, the widget that gets the clicked file, and the side it is fixed to
 * 
 * @param {{folder: string, feeds: string, dock: string}} value - feeds: a widget name, "auto" for the first that takes files, "" for none
 */
function FileSettings({value, onChange}){

    const change = (part) => onChange({...value, ...part})

    return (
        <div className="tw-flex tw-flex-col tw-gap-3 tw-text-sm">
            <FolderInput label="Folder to show" value={value.folder} placeholder="The folder set in Files" onChange={(folder) => change({folder})} />

            <TargetChoice label="Send the clicked file to" value={value.feeds} files more={[{value: "", label: "Nothing"}]}
                            onChange={(feeds) => change({feeds})}>
                {(name) => <span className="tw-text-gray-600">{name} works in this folder too.</span>}
            </TargetChoice>

            <div className="tw-flex tw-flex-col tw-gap-1">
                <span>Side panel</span>
                <Segmented value={value.dock} onChange={(dock) => change({dock})}
                            options={[{value: "left", label: "Left"}, {value: "right", label: "Right"}, {value: "", label: "Off"}]} />
            </div>
        </div>
    )
}


export default FileSettings
