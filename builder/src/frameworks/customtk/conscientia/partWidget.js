import Tools from "../../../canvas/constants/tools"
import { convertObjectToKeyValueString, removeKeyFromObject } from "../../../utils/common"
import { CustomTkBase } from "../widgets/base"
import ChatPreview from "./chatPreview"
import ResultPreview from "./resultPreview"

// how each field is filled in, the others are typed
const CONTROLS = {path: "browse", branch: "choose", document_id: "choose"}


/**
 * makes the widget class for one Conscientia part: a chat with the inputs of the part above it
 */
function createPartWidget(part, inputs){

    // the branch comes first, because it decides which documents there are (PartPanel in conscientia_client.py)
    const fields = Object.entries(inputs).sort(([a], [b]) => (b === "branch") - (a === "branch"))
                            .map(([field, label]) => ({label, control: CONTROLS[field] || "type"}))
    const asks = Object.keys(inputs).some(field => field !== "branch")

    return class ConscientiaPart extends CustomTkBase{

        static widgetType = `conscientia_${part.id.replaceAll("-", "_")}`
        static displayName = part.name

        static requiredImports = [...CustomTkBase.requiredImports, "import conscientia_client"]

        constructor(props) {
            super(props)

            this.droppableTags = null
            this.minSize = {width: 200, height: 220}

            this.state = {
                ...this.state,
                widgetName: part.name,
                size: { width: 360, height: 360 },
                attrs: {
                    ...removeKeyFromObject("layout", this.state.attrs),
                    title: {
                        label: "Title",
                        tool: Tools.INPUT,
                        toolProps: {placeholder: "Title", maxLength: 100},
                        value: part.name,
                        onChange: (value) => this.setAttrValue("title", value)
                    }
                }
            }
        }

        // "File" is a file to read, "Folder" one to search in (see conscientia_client.py)
        takesFiles = () => inputs.path === "File"

        componentDidMount(){
            super.componentDidMount()
            this.setAttrValue("styling.backgroundColor", "#2B2B2B")
            this.setWidgetInnerStyle("backgroundColor", "#2B2B2B")
        }

        generateCode(variableName, parent){
            const config = convertObjectToKeyValueString({
                name: JSON.stringify(this.getWidgetName()),
                part_id: JSON.stringify(part.id),
                title: JSON.stringify(this.getAttrValue("title")),
                inputs: JSON.stringify(inputs),
                fg_color: JSON.stringify(this.getAttrValue("styling.backgroundColor")),
                width: Math.trunc(this.state.size.width),
                height: Math.trunc(this.state.size.height)
            })

            return [
                `${variableName} = conscientia_client.PartPanel(master=${parent}, ${config})`,
                `${variableName}.${this.getLayoutCode()}`
            ]
        }

        getToolbarAttrs(){
            const {id, widgetName, size} = super.getToolbarAttrs()
            return {id, widgetName, title: this.state.attrs.title, size, ...this.state.attrs}
        }

        renderContent(){
            return <ChatPreview title={this.getAttrValue("title")} fields={fields} style={this.getInnerRenderStyling()}
                                placeholder={asks ? "Your question" : "What to search for"}
                                result={<ResultPreview kind={part.output_contract.kind} />} />
        }
    }
}


export default createPartWidget
