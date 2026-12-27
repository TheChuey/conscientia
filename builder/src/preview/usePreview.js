import { useEffect, useRef, useState } from "react"

import { Typography, message, notification } from "antd"

import { request } from "../squads/api"

const CHECK_EVERY = 1000 // ms
const PREVIEW_URL = "/app-preview"
const NOTICE = "app-preview" // one notice at a time

const toBase64 = (data) => new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result.split(",")[1] || "")
    reader.onerror = () => reject(new Error("A file of the design could not be read."))
    reader.readAsDataURL(new Blob([data]))
})

const send = async (files) => request(PREVIEW_URL, {
    files: await Promise.all(files.map(async ({fileName, folder, fileData}) => ({name: fileName, folder, content: await toBase64(fileData)})))
})

// tells two designs apart without reading the images and videos in them
const signatureOf = (files) => JSON.stringify(files.map(({fileName, folder, fileData}) => 
    [folder, fileName, typeof fileData === "string" ? fileData : fileData.size]))

function showFailure({error, install}){
    notification.error({
        key: NOTICE,
        placement: "bottomRight", // the Stop preview button is at the top right
        duration: 0,
        message: install ? "The preview needs a library that is not installed" : "The preview stopped with an error",
        description: install 
            ? <>
                Run this in PowerShell or a terminal, then choose Preview again:
                <Typography.Paragraph copyable code className="tw-mt-2 !tw-mb-0 tw-break-all">{install}</Typography.Paragraph>
            </>
            : <>
                <pre className="tw-m-0 tw-max-h-[200px] tw-overflow-auto tw-text-xs tw-whitespace-pre-wrap">{error}</pre>
                It opens again when you change the design.
            </>
    })
}


/**
 * runs the design as a real Python window on this computer, and again after each change to it
 * 
 * @param {() => {fileData: string | Blob, fileName: string, folder: string}[]} buildFiles - the files of the app, throws if the design can't run
 */
function usePreview(buildFiles){

    const [active, setActive] = useState(false)
    const [starting, setStarting] = useState(false)

    const build = useRef(buildFiles)
    build.current = buildFiles
    const sent = useRef("") // the design that is in the window

    const start = async () => {
        setStarting(true)
        notification.destroy(NOTICE)
        try {
            const files = build.current()
            sent.current = signatureOf(files)
            await send(files)
            setActive(true)
        } catch (err) {
            message.error(err.message)
        }
        setStarting(false)
    }

    const stop = async () => {
        setActive(false)
        notification.destroy(NOTICE)
        try {
            await request(PREVIEW_URL, undefined, "DELETE")
        } catch (err) {
            message.error(err.message)
        }
    }

    useEffect(() => {
        if (!active) return
        let current = true
        let timer
        let seen = sent.current // the design at the last check
        let failureShown = false

        const check = async () => {
            const status = await request(PREVIEW_URL)
            if (!current) return
            if (status.state === "failed" && !failureShown) {
                failureShown = true
                showFailure(status)
            }
            if (status.state === "closed" || status.state === "off" || status.install) return setActive(false)

            let files
            try {
                files = build.current()
            } catch {
                return // for a moment there is no window to run, such as while the canvas is cleared
            }
            const signature = signatureOf(files)
            // wait until a change is finished, so that typing a word doesn't open a window for each letter
            if (signature !== sent.current && signature === seen) {
                sent.current = signature
                failureShown = false
                notification.destroy(NOTICE)
                await send(files)
            }
            seen = signature
        }

        const loop = async () => {
            try {
                await check()
            } catch (err) {
                if (!current) return
                message.error(err.message)
                setActive(false)
            }
            if (current) timer = setTimeout(loop, CHECK_EVERY)
        }
        timer = setTimeout(loop, CHECK_EVERY)

        return () => {
            current = false
            clearTimeout(timer)
        }
    }, [active])

    return {active, starting, start, stop}
}


export default usePreview
