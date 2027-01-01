export const FILE_MANAGER = "conscientia_file_manager"

/**
 * what a button can do. The names are those of press() in conscientia_client.py
 * needs: the kind of widget it works on, "text" and "link" are what the designer writes
 */
export const ACTIONS = {
    send: {label: "Send a message", needs: "conversation"},
    new_chat: {label: "New chat", needs: "conversation"},
    stop: {label: "Stop", needs: "conversation"},
    save_answer: {label: "Save result", needs: "conversation"},
    save_chat: {label: "Save conversation", needs: "conversation"},
    open: {label: "Open", needs: "files"},
    rename: {label: "Rename", needs: "files"},
    delete: {label: "Delete", needs: "files"},
    new_file: {label: "New file", needs: "files"},
    new_folder: {label: "New folder", needs: "files"},
    refresh: {label: "Refresh", needs: "files"},
    web_page: {label: "Open a web page", needs: ""},
    close: {label: "Close the window", needs: ""},
    part: {label: "Run a part with your own boxes", needs: ""}
}

export const NO_ACTION = {kind: "", target: "auto", text: "", link: "", part: "", question: "", input: "", output: ""}

/**
 * @returns {string} - what is missing for the action to work, "" when it is complete
 */
export function whatIsMissing({kind, text, link, part, question, input, output}){
    if (kind === "send" && !text.trim()) return "Write the message to send."
    if (kind === "web_page" && !/^https?:\/\/\S+$/.test(link.trim())) return "Write an address that starts with https://"
    if (kind === "part" && !(part && question && input && output)) return "Choose the part and all three boxes."
    return ""
}

/**
 * @returns {boolean} - if the widget is one the action can work on
 */
export function canTake(needs, widget){
    const type = widget?.constructor.widgetType || ""
    if (needs === "files") return type === FILE_MANAGER
    return needs === "conversation" && type.startsWith("conscientia_") && type !== FILE_MANAGER
}
