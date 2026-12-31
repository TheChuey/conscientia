import { useEffect, useState } from "react"

import { request } from "../squads/api"

const SHOWN = 30
const WAIT = 500 // ms after the last key typed in the folder's box


/**
 * the file manager as it looks in the exported window (FileManagerPanel in conscientia_client.py), with the real files of its folder
 */
function FilePreview({title, folder, style}){

    const [entries, setEntries] = useState([])
    const [problem, setProblem] = useState("")

    useEffect(() => {
        let current = true
        const timer = setTimeout(() => {
            request(`/file-manager/list?${new URLSearchParams({folder})}`)
                .then(listing => { if (current) { setEntries(listing.entries); setProblem("") } })
                .catch(err => { if (current) { setEntries([]); setProblem(err.message) } })
        }, WAIT)
        return () => { current = false; clearTimeout(timer) }
    }, [folder])

    const button = "tw-rounded-md tw-bg-[#1F6AA5] tw-text-white tw-text-center tw-text-xs tw-py-1 tw-truncate"

    return (
        <div className="tw-w-full tw-h-full tw-rounded-md tw-overflow-hidden" style={style}>
            <div className="tw-w-full tw-h-full tw-flex tw-flex-col tw-gap-2 tw-p-2 tw-text-sm">
                <div className="tw-text-white tw-font-medium tw-truncate">{title}</div>
                <div className="tw-flex-1 tw-min-h-0 tw-overflow-hidden tw-rounded-md tw-bg-[#23262B] tw-p-2 tw-text-[#DCE4EE]">
                    {entries.slice(0, SHOWN).map(({path, name, type}) => 
                        <div key={path} className="tw-truncate">{type === "directory" ? "▸" : "\u00a0\u00a0"} {name}</div>)}
                    {!entries.length && <div className="tw-text-[#9FB3C8]">{problem || "This folder is empty."}</div>}
                </div>
                <div className="tw-grid tw-grid-cols-3 tw-gap-1 tw-shrink-0">
                    {["Open", "Rename", "Delete", "New file", "New folder", "Refresh"].map(label => <div key={label} className={button}>{label}</div>)}
                </div>
            </div>
        </div>
    )
}


export default FilePreview
