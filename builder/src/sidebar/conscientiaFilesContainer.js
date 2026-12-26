import { useEffect, useState } from "react"

import { Button, Input, Select, Tree } from "antd"

// The dev server forwards /conscientia to the Conscientia server (see webpack.config.js)
const FILES_URL = "/conscientia/api/file-manager"

async function request(path, body){
    let response
    try {
        response = await fetch(FILES_URL + path, body && {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(body)
        })
    } catch {
        throw new Error("Could not reach Conscientia.")
    }

    const data = await response.json().catch(() => null)
    if (!data) throw new Error("Could not reach Conscientia. Start it with python server.py, then reload.")
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Conscientia refused the request.")
    return data
}

async function listFolder(path=""){
    const {entries} = await request(`/list?path=${encodeURIComponent(path)}`)
    return entries.map(entry => ({key: entry.path, title: entry.name, isLeaf: entry.type !== "directory"}))
}

function withChildren(nodes, key, children){
    return nodes.map(node => {
        if (node.key === key) return {...node, children}
        return node.children ? {...node, children: withChildren(node.children, key, children)} : node
    })
}


/**
 * Conscientia's File Manager: the folder its parts read files from, and the files in it
 */
function ConscientiaFilesContainer(){

    const [folders, setFolders] = useState([])
    const [active, setActive] = useState("") // the folder Conscientia uses now
    const [path, setPath] = useState("")
    const [files, setFiles] = useState([])
    const [error, setError] = useState("")
    const [busy, setBusy] = useState(false)

    const attempt = async (action) => {
        setBusy(true)
        setError("")
        try {
            await action()
        } catch (err) {
            setError(err.message)
        }
        setBusy(false)
    }

    const show = async ({roots, active_path}) => {
        setFolders(roots)
        setActive(active_path)
        setPath(active_path)
        setFiles(await listFolder())
    }

    const load = () => attempt(async () => show(await request("/roots")))

    const use = (folder) => attempt(async () => show(await request("/roots/select", {path: folder})))

    const save = () => attempt(async () => {
        // Conscientia answers with the folder's full path, which is what it can select
        const {added, unchanged} = await request("/roots/manage", {action: "add", paths: [path]})
        await show(await request("/roots/select", {path: [...added, ...unchanged][0]}))
    })

    const loadChildren = async ({key}) => {
        try {
            const children = await listFolder(key)
            setFiles(current => withChildren(current, key, children))
        } catch (err) {
            setError(err.message)
        }
    }

    useEffect(() => { load() }, [])

    return (
        <div className="tw-w-full tw-p-3 tw-flex tw-flex-col tw-gap-2 tw-text-sm">
            <label htmlFor="conscientia-folder">Folder Conscientia uses</label>
            <Input id="conscientia-folder" value={path} placeholder="C:\Projects\my-files"
                    onChange={(e) => setPath(e.target.value)} onPressEnter={save} />
            <Button type="primary" onClick={save} loading={busy} disabled={!path.trim() || path === active}>
                Save folder
            </Button>

            {folders.length > 1 && <>
                <span>Saved folders</span>
                <Select value={active} onChange={use} disabled={busy}
                        options={folders.map(folder => ({value: folder.path, label: folder.name}))} />
            </>}

            {error && <div role="alert" className="tw-text-red-500">{error}</div>}

            <Tree key={active} treeData={files} loadData={loadChildren} selectable={false} />

            <Button onClick={load} disabled={busy}>Reload files</Button>
        </div>
    )
}


export default ConscientiaFilesContainer
