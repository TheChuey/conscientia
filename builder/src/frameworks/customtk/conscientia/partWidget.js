import Tools from "../../../canvas/constants/tools"
import { convertObjectToKeyValueString, removeKeyFromObject } from "../../../utils/common"
import { CustomTkBase } from "../widgets/base"


/**
 * makes the widget class for one Conscientia part: a panel with a question box, its inputs, a Run button and the result
 */
function createPartWidget(part, inputs){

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
                size: { width: 300, height: 280 },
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

        componentDidMount(){
            super.componentDidMount()
            this.setAttrValue("styling.backgroundColor", "#2B2B2B")
            this.setWidgetInnerStyle("backgroundColor", "#2B2B2B")
        }

        generateCode(variableName, parent){
            const config = convertObjectToKeyValueString({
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
            const box = "tw-rounded-md tw-border tw-border-solid tw-border-gray-500 tw-bg-[#343638] tw-px-2 tw-py-1 tw-text-gray-400"

            return (
                <div className="tw-w-full tw-h-full tw-rounded-md tw-overflow-hidden" style={this.getInnerRenderStyling()}>
                    <div className="tw-w-full tw-h-full tw-flex tw-flex-col tw-gap-2 tw-p-3 tw-text-sm">
                        <div className="tw-text-white tw-font-medium">{this.getAttrValue("title")}</div>
                        {["Question", ...Object.values(inputs)].map(label => <div key={label} className={box}>{label}</div>)}
                        <div className="tw-rounded-md tw-bg-[#1F6AA5] tw-py-1 tw-text-center tw-text-white">Run</div>
                        <div className={box} style={{flexGrow: 1}}>Result</div>
                    </div>
                </div>
            )
        }
    }
}


export default createPartWidget
