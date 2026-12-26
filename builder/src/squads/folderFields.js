import { useEffect, useState } from "react"

import { Button, Input } from "antd"
import { FolderOpenOutlined } from "@ant-design/icons"

import { request } from "./api"


/**
 * a Windows folder to type, paste or choose in the folder window that Conscientia opens on its computer
 */
export function FolderInput({label, value="", placeholder, problem, onChange}){

    const [browsing, setBrowsing] = useState(false)
    const [message, setMessage] = useState("")

    const browse = async () => {
        setBrowsing(true)
        setMessage("The folder window is open. Look for it on the taskbar if you don't see it.")
        try {
            const {folder, message: reason} = await request("/squads/pick-folder", {initial: value})
            if (folder) onChange(folder)
            setMessage(reason)
        } catch (err) {
            setMessage(err.message)
        }
        setBrowsing(false)
    }

    return (
        <div className="tw-flex tw-flex-col tw-gap-1 tw-text-sm">
            <span>{label}</span>
            <div className="tw-flex tw-gap-1">
                <Input value={value} aria-label={label} placeholder={placeholder} status={problem ? "error" : ""} allowClear
                        onChange={(e) => onChange(e.target.value)} />
                <Button icon={<FolderOpenOutlined />} loading={browsing} onClick={browse}>Browse</Button>
            </div>
            {problem && <div role="alert" className="tw-text-red-600">{problem}</div>}
            {message && <div className="tw-text-gray-600">{message}</div>}
        </div>
    )
}


/**
 * where a box's files are: one folder for the box and, if wanted, another for each of its file tools
 * 
 * @param {string[]} uses - what the box does in its folder
 * @param {object[]} tools - its tools that can have a folder of their own
 */
function FolderFields({settings, uses, tools, problems={}, onChange}){

    const {folder, tool_folders: toolFolders={}} = settings
    const [active, setActive] = useState("") // the folder set in the Files tab

    useEffect(() => {
        request("/file-manager/roots").then(({active_path}) => setActive(active_path)).catch(() => setActive(""))
    }, [])

    return (
        <div className="tw-flex tw-flex-col tw-gap-2 tw-p-2 tw-rounded-md tw-bg-white tw-border-solid tw-border-[1px] tw-border-gray-300" data-folders>
            <span className="tw-font-medium"><FolderOpenOutlined /> Folder</span>
            <FolderInput label={`${uses.join(". ")}:`} value={folder} problem={problems[""]} placeholder={active || "C:\\Projects\\my-files"}
                            onChange={(path) => onChange({folder: path || undefined})} />
            {!folder && active && <span className="tw-text-xs tw-text-gray-600 tw-break-words">Now uses the shared folder, {active}</span>}

            {tools.length > 1 && 
                <details open={Object.values(toolFolders).some(Boolean)}>
                    <summary className="tw-cursor-pointer tw-text-sm">A different folder for one tool</summary>
                    <div className="tw-flex tw-flex-col tw-gap-2 tw-mt-2">
                        {tools.map(({name}) => (
                            <FolderInput key={name} label={name} value={toolFolders[name]} problem={problems[name]} placeholder="Same as the box"
                                            onChange={(path) => onChange({tool_folders: {...toolFolders, [name]: path}})} />
                        ))}
                    </div>
                </details>}

            {tools.some(({name}) => name === "delete_file") && 
                <span className="tw-text-sm tw-text-orange-700">This agent can delete files here. Choose a folder that holds only its work.</span>}
        </div>
    )
}


export default FolderFields
