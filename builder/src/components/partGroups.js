import { useEffect, useState } from "react"

import { DownOutlined, RightOutlined } from "@ant-design/icons"

const SAVED_CLOSED = "closed-part-groups"

const readClosed = () => {
    try {
        const saved = JSON.parse(localStorage.getItem(SAVED_CLOSED))
        return Array.isArray(saved) ? saved : []
    } catch {
        return []
    }
}

/**
 * lists parts under the heading of their category. Conscientia sends them in the right order. A heading opens and closes its
 * group, and the browser remembers which ones are closed.
 * @param {{parts: {category: string}[], children: (parts: object[]) => React.ReactNode}} props - children draws the parts of one group
 */
function PartGroups({parts, children}){

    const [closed, setClosed] = useState(readClosed)

    // the Window and the Squad screen both have this list, so a change in one shows in the other
    useEffect(() => {
        const update = () => setClosed(readClosed())
        window.addEventListener("localStorageChange", update)
        return () => window.removeEventListener("localStorageChange", update)
    }, [])

    const toggle = (name) => {
        const changed = closed.includes(name) ? closed.filter(found => found !== name) : [...closed, name]
        setClosed(changed)
        localStorage.setItem(SAVED_CLOSED, JSON.stringify(changed))
    }

    const groups = new Map()
    for (const part of parts) groups.set(part.category, [...(groups.get(part.category) || []), part])

    return [...groups].map(([name, members]) => {
        const open = !closed.includes(name)
        return (
            <section key={name} className="tw-w-full tw-flex tw-flex-col tw-gap-2" aria-label={`${name} parts`} data-part-group={name}>
                <button type="button" aria-expanded={open} onClick={() => toggle(name)}
                        className="tw-w-full tw-flex tw-gap-2 tw-place-items-center tw-px-1 tw-py-1.5 tw-border-0 tw-border-b-[1px] tw-border-solid
                                    tw-border-gray-300 tw-bg-transparent tw-text-[15px] tw-font-medium tw-text-black tw-cursor-pointer">
                    {open ? <DownOutlined /> : <RightOutlined />}
                    <span>{name}</span>
                    <span className="tw-ml-auto tw-text-[13px] tw-font-normal tw-text-gray-700">{members.length}</span>
                </button>
                {open && children(members)}
            </section>
        )
    })
}


export default PartGroups
