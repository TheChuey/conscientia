import { CHAT_COLORS } from "./chatPreview"

// what the result of a part looks like, by the kind of its output
const EXAMPLES = {
    passages: {text: "A passage that answers the question.", source: "Where it is from"},
    url: {title: "Title of the page", text: "https://example.org/page", button: "Open page"},
    file_path: {title: "docs/report.txt", button: "Open file"},
    document_id: {title: "report.md", text: "The passage that was found."},
    issues: {badge: "No problems found"}
}


/**
 * an example of a result, as PartPanel in conscientia_client.py shows it. Only for the designer, the window starts empty
 */
function ResultPreview({kind}){
    const example = EXAMPLES[kind]
    if (!example) return null

    return (
        <div className="tw-flex tw-flex-col tw-gap-1 tw-opacity-60">
            <span className="tw-text-xs" style={{color: CHAT_COLORS.soft}}>Example of a result</span>
            {example.badge ?
                <span className="tw-rounded-[10px] tw-px-3 tw-py-1 tw-w-fit tw-text-white" style={{background: "#2E7D4F"}}>{example.badge}</span>
                :
                <div className="tw-rounded-lg tw-px-3 tw-py-2 tw-flex tw-flex-col" style={{background: CHAT_COLORS.theirs, color: CHAT_COLORS.text}}>
                    {example.title && <span className="tw-font-medium tw-text-white">{example.title}</span>}
                    {example.text && <span className="tw-break-words">{example.text}</span>}
                    <span className="tw-text-xs" style={{color: CHAT_COLORS.soft}}>{example.source || example.button}</span>
                </div>}
        </div>
    )
}


export default ResultPreview
