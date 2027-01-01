import Tools from "../../../canvas/constants/tools"
import {
    AudioPreview, FilePickerPreview, GalleryPreview, ProgressPreview, SearchPreview, StepsPreview, stepsOf
} from "../../../panels/panelPreviews"
import PanelSettings from "../../../panels/panelSettings"
import { convertObjectToKeyValueString, removeKeyFromObject } from "../../../utils/common"
import { CustomTkBase } from "../widgets/base"


/**
 * makes the widget class for one panel of conscientia_widgets.py
 * 
 * @param {object} settings - its settings with their first values. They are also the arguments of the panel
 * @param {object} toolProps - for PanelSettings
 */
function createPanelWidget({widgetType, displayName, panel, size, minSize, settings, toolProps, Preview, requirements=[]}){

    return class PanelWidget extends CustomTkBase{

        static widgetType = widgetType
        static displayName = displayName
        static toolbarWidth = 320

        static requiredImports = [...CustomTkBase.requiredImports, "import conscientia_widgets"]
        static requirements = [...CustomTkBase.requirements, ...requirements]

        constructor(props) {
            super(props)

            this.droppableTags = null
            this.minSize = minSize

            this.state = {
                ...this.state,
                widgetName: displayName,
                size,
                attrs: {
                    ...removeKeyFromObject("layout", this.state.attrs),
                    settings: {
                        label: "Settings",
                        tool: Tools.CUSTOM,
                        Component: PanelSettings,
                        toolProps,
                        value: settings,
                        onChange: (value) => this.setAttrValue("settings", value)
                    }
                }
            }
        }

        componentDidMount(){
            super.componentDidMount()
            this.setAttrValue("styling.backgroundColor", "#2B2B2B")
            this.setWidgetInnerStyle("backgroundColor", "#2B2B2B")
        }

        generateCode(variableName, parent){
            const values = this.getAttrValue("settings")

            // a JSON text or list is also a Python one
            const config = convertObjectToKeyValueString({
                ...Object.fromEntries(Object.entries(values).map(([key, value]) => [key, JSON.stringify(key === "steps" ? stepsOf(value) : value)])),
                fg_color: JSON.stringify(this.getAttrValue("styling.backgroundColor")),
                width: Math.trunc(this.state.size.width),
                height: Math.trunc(this.state.size.height)
            })

            return [
                `${variableName} = conscientia_widgets.${panel}(master=${parent}, ${config})`,
                `${variableName}.${this.getLayoutCode()}`
            ]
        }

        getToolbarAttrs(){
            const {id, widgetName, size} = super.getToolbarAttrs()
            return {id, settings: this.state.attrs.settings, widgetName, size, ...this.state.attrs}
        }

        renderContent(){
            return (
                <div className="tw-w-full tw-h-full tw-rounded-md tw-overflow-hidden tw-text-sm" style={{...this.getInnerRenderStyling(), color: "#DCE4EE"}}>
                    <Preview {...this.getAttrValue("settings")} />
                </div>
            )
        }
    }
}

const LINE = {size: {width: 360, height: 52}, minSize: {width: 200, height: 44}}

export const FilePicker = createPanelWidget({
    ...LINE, widgetType: "panel_file_picker", displayName: "File picker", panel: "FilePickerPanel", Preview: FilePickerPreview,
    settings: {title: "No file chosen", target: "auto"}, 
    toolProps: {targetLabel: "Send the file to", files: true, note: "The agent or part then works in the folder of that file."}
})

export const SearchBox = createPanelWidget({
    ...LINE, widgetType: "panel_search", displayName: "Search box", panel: "SearchPanel", Preview: SearchPreview,
    settings: {placeholder: "What are you looking for?", before: "", target: "auto"}, 
    toolProps: {targetLabel: "Send the search to", note: "The answer appears there."}
})

export const ProgressBar = createPanelWidget({
    ...LINE, widgetType: "panel_progress", displayName: "Progress bar", panel: "ProgressPanel", Preview: ProgressPreview,
    settings: {target: "auto"}, 
    toolProps: {targetLabel: "Show the work of", note: "It shows how long the work takes. Only a Step checklist can say how far it is."}
})

export const StepChecklist = createPanelWidget({
    widgetType: "panel_steps", displayName: "Step checklist", panel: "StepsPanel", Preview: StepsPreview,
    size: {width: 300, height: 220}, minSize: {width: 180, height: 120},
    settings: {title: "Steps", steps: "", target: "auto"}, 
    toolProps: {targetLabel: "Send the steps to", note: "Run sends each step as a message, after the one before it is answered. It stops when one fails."}
})

export const ImageGallery = createPanelWidget({
    widgetType: "panel_gallery", displayName: "Image gallery", panel: "GalleryPanel", Preview: GalleryPreview, requirements: ["pillow"],
    size: {width: 360, height: 300}, minSize: {width: 180, height: 180},
    settings: {title: "Images", folder: ""}, toolProps: {note: "Images in folders inside this one are not shown."}
})

export const AudioPlayer = createPanelWidget({
    widgetType: "panel_audio", displayName: "Audio player", panel: "AudioPanel", Preview: AudioPreview, requirements: ["pygame-ce"],
    size: {width: 320, height: 240}, minSize: {width: 240, height: 160},
    settings: {title: "Sounds", folder: ""}, toolProps: {note: "Plays MP3, WAV, OGG and FLAC. It needs the library pygame-ce. Preview shows how to install it."}
})
