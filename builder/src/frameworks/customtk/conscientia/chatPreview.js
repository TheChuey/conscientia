import { DownOutlined } from "@ant-design/icons"

export const CHAT_COLORS = {box: "#343638", mine: "#1F6AA5", theirs: "#3A3D42", text: "#DCE4EE", soft: "#9FB3C8"}

const Bubble = ({mine, children}) => (
    <div className="tw-rounded-[10px] tw-px-3 tw-py-2 tw-max-w-[85%] tw-w-fit tw-break-words tw-whitespace-pre-wrap"
            style={{background: mine ? CHAT_COLORS.mine : CHAT_COLORS.theirs, color: mine ? "#fff" : CHAT_COLORS.text, 
                    alignSelf: mine ? "flex-end" : "flex-start"}}>
        {children}
    </div>
)

const Field = ({label, control, box}) => {
    const background = CHAT_COLORS.box

    if (control === "choose")
        return (
            <div className="tw-flex tw-flex-col">
                <span className="tw-text-xs" style={{color: CHAT_COLORS.soft}}>{label}</span>
                <div className={`${box} tw-text-right`} style={{background}}><DownOutlined /></div>
            </div>
        )

    return (
        <div className="tw-flex tw-gap-2">
            <div className={`${box} tw-flex-1 tw-truncate`} style={{background}}>{label}</div>
            {control === "browse" && 
                <div className="tw-rounded-md tw-px-2 tw-py-1 tw-text-white" style={{background: CHAT_COLORS.mine}}>Browse</div>}
        </div>
    )
}


/**
 * a chat as it looks in the exported window (_ChatPanel in conscientia_client.py)
 * 
 * @param {{label: string, control: "type" | "browse" | "choose"}[]} fields - boxes above the conversation
 * @param {{mine?: boolean, text: string}[]} messages
 * @param {React.ReactNode} result - shown after the messages
 */
function ChatPreview({title, fields=[], messages=[], result, placeholder="Type a message", style, children, ...props}){
    const box = "tw-rounded-md tw-border tw-border-solid tw-border-gray-500 tw-px-2 tw-py-1 tw-text-gray-400"

    return (
        <div className="tw-w-full tw-h-full tw-rounded-md tw-overflow-hidden" style={style} {...props}>
            <div className="tw-w-full tw-h-full tw-flex tw-flex-col tw-gap-2 tw-p-3 tw-text-sm">
                <div className="tw-flex tw-place-items-center tw-gap-2 tw-text-white">
                    <span className="tw-font-medium tw-flex-1 tw-truncate">{title}</span>
                    <span className="tw-rounded-md tw-border tw-border-solid tw-border-gray-500 tw-px-2 tw-text-xs tw-py-[2px] tw-shrink-0">New chat</span>
                </div>
                {fields.map(field => <Field key={field.label} {...field} box={box} />)}
                <div className="tw-flex-1 tw-min-h-0 tw-overflow-hidden tw-flex tw-flex-col tw-gap-2">
                    {messages.map(({mine, text}, index) => <Bubble key={index} mine={mine}>{text}</Bubble>)}
                    {result}
                </div>
                {children}
                <div className="tw-flex tw-gap-2 tw-shrink-0">
                    <div className={`${box} tw-flex-1 tw-truncate`} style={{background: CHAT_COLORS.box}}>{placeholder}</div>
                    <div className="tw-rounded-md tw-px-3 tw-py-1 tw-text-white" style={{background: CHAT_COLORS.mine}}>Send</div>
                </div>
            </div>
        </div>
    )
}


export default ChatPreview
