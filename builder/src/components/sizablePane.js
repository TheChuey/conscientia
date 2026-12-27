import { useEffect, useState } from "react"

import { CompressOutlined, ExpandOutlined } from "@ant-design/icons"
import { Button } from "antd"

const MIN_SIZE = 260
const KEY_STEP = 40

/**
 * a panel at the right or bottom edge. Drag its border to change its size, or open it over the whole screen.
 * The content stays mounted when it opens large, so typed text and results are kept.
 * 
 * @param {"right" | "bottom"} edge - the side of the screen the panel is at
 * @param {string} name - the size is remembered in the browser under this name
 * @param {string} title
 * @param {number} [defaultSize] - without it the panel is as large as its content, until it is dragged
 * @param {number} maxShare - the most of the screen it can take, from 0 to 1
 * @param {boolean} large
 * @param {(large: boolean) => void} onLargeChange
 */
function SizablePane({edge, name, title, defaultSize=null, maxShare, large, onLargeChange, className="", children, ...props}){

    const savedAs = `conscientia-size-${name}`
    const [size, setSize] = useState(() => Number(localStorage.getItem(savedAs)) || defaultSize)

    const isRight = edge === "right"

    const resize = (wanted) => {
        const screen = isRight ? window.innerWidth : window.innerHeight
        const changed = Math.round(Math.max(Math.min(MIN_SIZE, screen * maxShare), Math.min(wanted, screen * maxShare)))
        setSize(changed)
        localStorage.setItem(savedAs, changed)
    }

    const drag = (event) => {
        if (!event.currentTarget.hasPointerCapture(event.pointerId)) return
        const {right, bottom} = event.currentTarget.parentElement.getBoundingClientRect()
        resize(isRight ? right - event.clientX : bottom - event.clientY)
    }

    const resizeWithKeyboard = (event) => {
        const direction = {[isRight ? "ArrowLeft" : "ArrowUp"]: 1, [isRight ? "ArrowRight" : "ArrowDown"]: -1}[event.key]
        if (!direction) return
        event.preventDefault()
        const {width, height} = event.currentTarget.parentElement.getBoundingClientRect()
        resize((isRight ? width : height) + direction * KEY_STEP)
    }

    useEffect(() => {
        if (!large) return
        const closeWithKey = (event) => {
            // Escape closes an open menu or dialog first
            if (event.key === "Escape" && !document.querySelector(".ant-select-open, .ant-modal-wrap:not([style*='display: none'])")) onLargeChange(false)
        }
        window.addEventListener("keydown", closeWithKey)
        return () => window.removeEventListener("keydown", closeWithKey)
    }, [large, onLargeChange])

    // the panel takes the same room on the screen at every text size, so larger text never covers what is next to it
    const onScreen = (length) => `calc(${length} / var(--pane-zoom))`
    const limit = onScreen(`${maxShare * 100}${isRight ? "vw" : "vh"}`)
    const sized = isRight ? {width: onScreen(`${size}px`), maxWidth: limit} 
                    : size ? {height: onScreen(`${size}px`), maxHeight: limit} 
                    : {minHeight: onScreen("150px"), maxHeight: onScreen("34vh / var(--pane-zoom)")}

    return (
        <>
            {large && <div className="tw-fixed tw-inset-0 tw-z-[900] tw-bg-[#00000080]" onClick={() => onLargeChange(false)} />}
            <div className={`pane tw-box-border tw-flex tw-flex-col tw-border-solid tw-border-gray-300 ${className}
                            ${large ? "pane-large tw-border-[1px] tw-rounded-lg tw-shadow-xl" 
                                    : `tw-relative tw-shrink-0 tw-border-0 ${isRight ? "tw-border-l-[1px]" : "tw-border-t-[1px]"}`}`}
                    style={large ? undefined : sized} {...(large && {role: "dialog", "aria-label": title})} {...props}>
                {!large && 
                    <div role="separator" tabIndex={0} aria-orientation={isRight ? "vertical" : "horizontal"} aria-label={`Size of ${title}`}
                            title="Drag to change the size" onKeyDown={resizeWithKeyboard}
                            onPointerDown={(e) => { e.preventDefault(); e.currentTarget.setPointerCapture(e.pointerId) }} onPointerMove={drag}
                            className={`tw-absolute tw-z-10 tw-touch-none hover:tw-bg-blue-500 focus-visible:tw-bg-blue-500 tw-outline-none
                                        ${isRight ? "tw-left-[-4px] tw-top-0 tw-h-full tw-w-[7px] tw-cursor-col-resize" 
                                                    : "tw-top-[-4px] tw-left-0 tw-w-full tw-h-[7px] tw-cursor-row-resize"}`} />}
                <div className="tw-shrink-0 tw-flex tw-place-items-center tw-justify-between tw-px-4 tw-pt-2">
                    <span className="tw-text-sm tw-text-gray-600">{title}</span>
                    <Button size="small" icon={large ? <CompressOutlined /> : <ExpandOutlined />} onClick={() => onLargeChange(!large)}
                            aria-label={large ? `Close large ${title}` : `Open ${title} large`}>
                        {large ? "Close" : "Open large"}
                    </Button>
                </div>
                <div className="tw-flex-1 tw-min-h-0 tw-overflow-y-auto tw-px-4 tw-py-3">{children}</div>
            </div>
        </>
    )
}


export default SizablePane
