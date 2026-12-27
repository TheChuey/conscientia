import { useEffect, useRef, useState } from "react"

import { Modal, message } from "antd"

import { fetchConscientiaParts } from "../frameworks/customtk/conscientia/parts"
import { request } from "../squads/api"
import { fromBase64, toBase64 } from "../utils/file"

const DESIGNS_URL = "/window-designs"
const LAST_OPEN = "conscientia-window"
const CHECK_EVERY = 1500 // ms
const SETTLE = 400 // ms until a new window has its final size and place

export const DEFAULT_NAME = "untitled project"

const settle = () => new Promise(resolve => setTimeout(resolve, SETTLE))

const typesIn = (nodes) => nodes.flatMap(({type, children}) => [type, ...typesIn(children)])


/**
 * saves the window on the canvas in Conscientia, and opens a saved one
 * 
 * @param {object} design - the parts of a design that the app holds
 * @param {React.RefObject} design.canvasRef
 * @param {string} design.framework
 * @param {string} design.name
 * @param {object[]} design.assets - the uploaded files
 * @param {(framework: string) => object[]} design.widgetsOf - the widgets in the sidebar for a framework
 * @param {(name: string) => void} design.setName
 * @param {(assets: object[]) => void} design.setAssets
 * @param {(framework: string) => void} design.showFramework - changes the framework without touching the canvas
 * @param {(framework: string) => void} design.startWindow - replaces what is on the canvas with an empty main window
 */
function useDesigns(design){

    const [openId, setOpenId] = useState(null) // null for a design that was never saved
    const [dirty, setDirty] = useState(false)
    const [busy, setBusy] = useState(false)

    const now = useRef(design)
    now.current = design
    const saved = useRef(null) // the design as it was when it was opened or saved
    const working = useRef(false)

    const snapshot = () => {
        const {canvasRef, framework, name, assets} = now.current
        return JSON.stringify([framework, name, assets.map(({uid}) => uid), canvasRef.current.serializeDesign()])
    }

    const isDirty = () => !working.current && saved.current !== null && snapshot() !== saved.current

    const markSaved = (state=snapshot()) => {
        saved.current = state
        setDirty(false)
    }

    const remember = (id) => {
        setOpenId(id)
        if (id) localStorage.setItem(LAST_OPEN, id)
        else localStorage.removeItem(LAST_OPEN)
    }

    /**
     * one save or open at a time
     */
    const attempt = async (action) => {
        if (working.current) return
        working.current = true
        setBusy(true)
        try {
            return await action()
        } catch (err) {
            message.error(err.message)
        } finally {
            working.current = false
            setBusy(false)
        }
    }

    /**
     * asks before unsaved changes are lost
     */
    const leave = (next) => {
        if (!isDirty()) return next()
        Modal.confirm({
            title: "Discard the unsaved changes?",
            content: "The window has changes that are not saved.",
            okText: "Discard",
            okButtonProps: {danger: true},
            onOk: () => { next() }
        })
    }

    const save = (overwrite=false) => attempt(async () => {
        const {canvasRef, framework, name, assets} = now.current
        const state = snapshot()
        try {
            const {id, name: savedName} = await request(DESIGNS_URL, {
                name, framework, overwrite,
                replaces: openId || "",
                widgets: canvasRef.current.serializeDesign(),
                assets: await Promise.all(assets.map(async ({name, type, fileType, originFileObj}) => 
                    ({name, type: type || "", fileType, content: await toBase64(originFileObj)})))
            })
            remember(id)
            markSaved(state)
            message.success(`${savedName} was saved.`)
        } catch (err) {
            if (err.status !== 409) throw err
            Modal.confirm({
                title: `Replace ${name}?`,
                content: "Another design has this name. If you replace it, the other one moves to library/.trash.",
                okText: "Replace",
                okButtonProps: {danger: true},
                onOk: () => { save(true) }
            })
        }
    })

    const load = (id) => attempt(async () => {
        const {canvasRef, widgetsOf, showFramework, setName, setAssets} = now.current
        const {name, framework, widgets, assets} = await request(`${DESIGNS_URL}/${id}`)

        const classes = new Map(widgetsOf(framework).map(({widgetClass}) => [widgetClass.widgetType, widgetClass]))
        if (typesIn(widgets).some(type => type.startsWith("conscientia_")))
            for (const {widgetClass} of await fetchConscientiaParts())
                if (widgetClass) classes.set(widgetClass.widgetType, widgetClass)

        const files = assets.map(({name, type, fileType, content}, index) => {
            const file = new File([fromBase64(content)], name, {type})
            return {
                uid: `${id}-${index}`, name, type, fileType, size: file.size, status: "done", originFileObj: file,
                previewUrl: ["image", "video"].includes(fileType) ? URL.createObjectURL(file) : ""
            }
        })

        showFramework(framework)
        setAssets(files)
        setName(name)
        const missing = await canvasRef.current.loadDesign(widgets, classes, files)
        await settle()
        remember(id)
        markSaved()
        if (missing.length)
            message.warning(`Left out, because the builder doesn't have them any more: ${[...new Set(missing)].join(", ")}`, 8)
    })

    /**
     * @param {string} framework
     * @param {boolean} keepFiles - keep the name and the uploaded files, for the same app in another framework
     */
    const start = (framework, keepFiles) => attempt(async () => {
        if (!keepFiles) {
            now.current.setName(DEFAULT_NAME)
            now.current.setAssets([])
        }
        now.current.startWindow(framework)
        await settle()
        remember(null)
        markSaved()
    })

    const remove = async (id) => {
        await request(`${DESIGNS_URL}/${id}`, undefined, "DELETE")
        if (id !== openId) return
        // what is on the canvas stays there, as a design that is not saved
        remember(null)
        saved.current = ""
    }

    // open the design of the last time
    useEffect(() => {
        const timer = setTimeout(() => {
            markSaved()
            const last = localStorage.getItem(LAST_OPEN)
            if (last) load(last)
        }, SETTLE)
        return () => clearTimeout(timer)
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    useEffect(() => {
        const timer = setInterval(() => setDirty(isDirty()), CHECK_EVERY)
        const warn = (event) => { if (isDirty()) event.preventDefault() }
        window.addEventListener("beforeunload", warn)
        return () => {
            clearInterval(timer)
            window.removeEventListener("beforeunload", warn)
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    return {
        openId, dirty, busy, remove,
        save: () => save(),
        open: (id, onOpen) => leave(() => { onOpen(); load(id) }),
        startNew: (onStart) => leave(() => { onStart(); start(now.current.framework, false) }),
        changeFramework: (framework) => leave(() => start(framework, true))
    }
}


export default useDesigns
