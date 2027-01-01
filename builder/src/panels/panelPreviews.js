import { CHAT_COLORS } from "../frameworks/customtk/conscientia/chatPreview"

const BLUE = "#3B8ED0", DARK = "#23262B"

const Push = ({children}) => (
    <div className="tw-rounded-md tw-px-3 tw-py-1 tw-text-white tw-shrink-0" style={{background: CHAT_COLORS.mine}}>{children}</div>
)

const Row = ({children}) => <div className="tw-w-full tw-h-full tw-flex tw-place-items-center tw-gap-2 tw-px-3">{children}</div>

const Column = ({title, button, children}) => (
    <div className="tw-w-full tw-h-full tw-flex tw-flex-col tw-gap-2 tw-p-3">
        <div className="tw-flex tw-place-items-center">
            <span className="tw-flex-1 tw-truncate tw-font-medium tw-text-white">{title}</span>
            {button && <Push>{button}</Push>}
        </div>
        {children}
    </div>
)

const Bar = ({part}) => (
    <div className="tw-flex-1 tw-h-2 tw-rounded tw-bg-gray-600"><div className="tw-h-2 tw-rounded" style={{width: part, background: BLUE}} /></div>
)

const stepsOf = (steps) => steps.split("\n").map(step => step.trim()).filter(Boolean)

// how each panel of conscientia_widgets.py looks
export const FilePickerPreview = ({title}) => <Row><span className="tw-flex-1 tw-truncate" style={{color: CHAT_COLORS.soft}}>{title}</span><Push>Choose file</Push></Row>

export const SearchPreview = ({placeholder}) => (
    <Row>
        <div className="tw-flex-1 tw-min-w-0 tw-truncate tw-rounded-md tw-border tw-border-solid tw-border-gray-500 tw-px-2 tw-py-1 tw-text-gray-400"
                style={{background: CHAT_COLORS.box}}>{placeholder || "\u00a0"}</div>
        <Push>Search</Push>
    </Row>
)

export const ProgressPreview = () => <Row><span>Ready</span><Bar part="40%" /></Row>

export const StepsPreview = ({title, steps}) => (
    <Column title={title} button="Run">
        <div className="tw-flex-1 tw-min-h-0 tw-overflow-hidden tw-flex tw-flex-col tw-gap-1">
            {stepsOf(steps).map((step, index) => <div key={index} className="tw-flex tw-gap-2"><span>○</span><span className="tw-break-words tw-min-w-0">{step}</span></div>)}
            {!stepsOf(steps).length && <span style={{color: CHAT_COLORS.soft}}>Write the steps in the settings</span>}
        </div>
    </Column>
)

export const GalleryPreview = ({title}) => (
    <Column title={title}>
        <div className="tw-flex-1 tw-min-h-0 tw-overflow-hidden tw-rounded-md tw-p-2 tw-flex tw-flex-wrap tw-gap-2 tw-content-start" style={{background: DARK}}>
            {["#4DA3E0", "#2E7D4F", "#A65A00", "#8C3A3A", "#6B7280"].map(color => 
                <div key={color} className="tw-w-20 tw-h-16 tw-rounded tw-opacity-60" style={{background: color}} />)}
        </div>
    </Column>
)

export const AudioPreview = ({title}) => (
    <Column title={title}>
        <div className="tw-flex-1 tw-min-h-0 tw-overflow-hidden tw-rounded-md tw-p-2 tw-opacity-60" style={{background: DARK}}>
            <div>first sound.mp3</div><div>second sound.wav</div>
        </div>
        <div className="tw-flex tw-place-items-center tw-gap-2"><Push>Play</Push><Bar part="25%" /><span>0:00</span></div>
    </Column>
)

export { stepsOf }
