import { nodeName } from "./model"
import { LEVELS } from "./levels"
import { guideOf, partnersOf } from "./guide"


const Chip = ({children}) => (
    <b className="tw-shrink-0 tw-w-[34px] tw-text-center tw-rounded tw-bg-gray-100 tw-text-gray-700 tw-text-[11px] tw-leading-[18px]">{children}</b>
)

/**
 * what goes in or what comes out, on one line unless it may wrap
 */
export const DataLine = ({side, label, wrap=false}) => (
    <span className="tw-flex tw-gap-1.5 tw-place-items-center tw-min-w-0 tw-text-xs" title={typeof label === "string" ? `${side}: ${label}` : undefined} data-side={side}>
        <Chip>{side}</Chip>
        <span className={wrap ? "tw-break-words tw-min-w-0" : "tw-truncate"}>{label}</span>
    </span>
)

const Block = ({title, children, ...props}) => (
    <div className="tw-p-2 tw-rounded-md tw-bg-white tw-border-solid tw-border-[1px] tw-border-gray-300" {...props}>
        <div className="tw-text-xs tw-text-gray-600">{title}</div>
        {children}
    </div>
)

const Down = () => <div className="tw-text-center tw-text-gray-600 tw-leading-5" aria-hidden>↓</div>

const Example = ({label, example}) => (
    <>
        <b className="first-letter:tw-uppercase tw-block">{label}</b>
        {example && <div className="tw-text-gray-600 tw-whitespace-pre-wrap tw-break-words">Example: {example}</div>}
    </>
)

/**
 * the boxes that a box is connected to on one side, or the ones that would fit there
 */
function Connected({squad, member, side, checks, items}){

    const incoming = side === "takes"
    const arrows = checks.filter(({from, to}) => (incoming ? to : from) === member.id && from !== to)
    const partners = partnersOf(member, side, items)

    if (!arrows.length) return (
        <div className="tw-mt-1" data-connected={side}>
            <span className="tw-text-gray-600">{incoming ? "Nothing goes in yet." : "It goes nowhere yet."}</span>
            {partners.length > 0 && ` ${incoming ? "Can come from" : "Can go to"}: ${partners.join(", ")}`}
        </div>
    )
    return (
        <div className="tw-mt-1" data-connected={side}>
            <span className="tw-text-gray-600">{incoming ? "Comes from" : "Goes to"}</span>
            {arrows.map(({from, to, level, message}) => (
                <div key={`${from} ${to}`}>
                    <span style={{color: LEVELS[level].color}}><b>{LEVELS[level].sign}</b> {nodeName(squad, incoming ? from : to)}</span>
                    {level !== "ok" && <div className="tw-text-gray-600 tw-pl-4">{message}</div>}
                </div>
            ))}
            {incoming && arrows.every(({level}) => level === "break") && partners.length > 0 && <div>Can come from: {partners.join(", ")}</div>}
        </div>
    )
}

/**
 * what goes into a part, step or agent, what it does with it, and what comes out
 * 
 * @param {object} [squad] - with it, the card also shows what the box is connected to
 */
function InOut({member, squad, checks=[], items=[]}){

    const {takes, does, gives} = guideOf(member)
    const connected = (side) => squad && <Connected squad={squad} member={member} side={side} checks={checks} items={items} />
    const reads = member.kind === "part" && !takes.label.includes("Lead")

    return (
        <div className="tw-text-sm" data-in-out={member.id}>
            <Block title="What goes in">
                <Example {...takes} />
                {reads && <div className="tw-text-gray-600">It also gets a task from the Lead.</div>}
                {connected("takes")}
            </Block>
            <Down />
            <Block title="What it does">
                <b>{does || "Does what its prompt says"}</b>
                {squad && member.kind === "step" && member.description !== does && 
                    <div className="tw-text-gray-600 first-letter:tw-uppercase">{member.description}</div>}
            </Block>
            <Down />
            <Block title="What comes out">
                <Example {...gives} />
                {connected("gives")}
            </Block>
        </div>
    )
}


export default InOut
