import Tools from "../../../canvas/constants/tools"
import { convertObjectToKeyValueString } from "../../../utils/common"
import { ACTIONS, NO_ACTION, whatIsMissing } from "../../../buttonActions/actions"
import ActionSettings from "../../../buttonActions/actionSettings"
import { toSnakeCase } from "../../../canvas/utils/utils"
import { CustomTkWidgetBase } from "./base"


class Button extends CustomTkWidgetBase{

    static widgetType = "button"
    static displayName = "Button"
    static toolbarWidth = 320

    constructor(props) {
        super(props)

        this.state = {
            ...this.state,
            size: { width: 80, height: 40 },
            widgetName: "Button",
            attrs: {
                ...this.state.attrs,
                buttonLabel: {
                    label: "Button Label",
                    tool: Tools.INPUT, // the tool to display, can be either HTML ELement or a constant string
                    toolProps: {placeholder: "Button label", maxLength: 100}, 
                    value: "Button",
                    onChange: (value) => this.setAttrValue("buttonLabel", value)
                },
                action: {
                    label: "Action",
                    tool: Tools.CUSTOM,
                    Component: ActionSettings,
                    value: NO_ACTION,
                    onChange: (value) => this.setAction(value)
                }

            }
        }
    }


    /**
     * a button that still has the label it came with, or that of its last action, is named after the new action
     */
    setAction(action){
        const last = this.getAttrValue("action")
        this.setAttrValue("action", action)
        if (action.kind && action.kind !== last.kind && ["Button", ACTIONS[last.kind]?.label].includes(this.getAttrValue("buttonLabel"))){
            const {label} = ACTIONS[action.kind]
            this.setAttrValue("buttonLabel", label)
            this.setWidgetSize(Math.max(this.state.size.width, label.length * 8 + 24), null) // the label fits on one line
        }
    }

    load(data, callback){
        const {"conscientia.part": part, "conscientia.question": question, "conscientia.input": input, 
                "conscientia.output": output, ...attrs} = data.attrs || {}

        // designs saved before there were actions name the part and its widgets one by one
        if (part && !attrs.action)
            attrs.action = {...NO_ACTION, kind: "part", part, question: toSnakeCase(question || ""), 
                            input: toSnakeCase(input || ""), output: toSnakeCase(output || "")}

        super.load(data.attrs ? {...data, attrs} : data, callback)
    }

    getActionCode(variableName){
        const action = this.getAttrValue("action")
        const {kind, target, text, link, part, question, input, output} = action

        if (!kind || whatIsMissing(action)) return []

        // the lambda looks the widgets up on click, so they can be created after the button
        if (kind === "part")
            return [`${variableName}.configure(command=lambda: conscientia_client.run_part(${JSON.stringify(part)}, ` +
                    `question=${question}, value=${input}, output=${output}, button=${variableName}))`]

        const config = convertObjectToKeyValueString({
            ...(ACTIONS[kind].needs && {target: JSON.stringify(target)}),
            ...(kind === "send" && {text: JSON.stringify(text.trim())}),
            ...(kind === "web_page" && {text: JSON.stringify(link.trim())})
        })
        return [`${variableName}.configure(command=lambda: conscientia_client.press(${variableName}, ${JSON.stringify(kind)}` +
                `${config && `, ${config}`}))`]
    }

    getImports(){
        return this.getActionCode("button").length ? [...super.getImports(), "import conscientia_client"] : super.getImports()
    }

    componentDidMount(){
        super.componentDidMount()
        this.setAttrValue("styling.backgroundColor", "#029CFF")
        this.setAttrValue("styling.foregroundColor", "#fff")
    }

    generateCode(variableName, parent){

        const labelText = this.getAttrValue("buttonLabel")

        const config = convertObjectToKeyValueString(this.getConfigCode())

        return [
                `${variableName} = ctk.CTkButton(master=${parent}, text=${JSON.stringify(labelText)})`,
                `${variableName}.configure(${config})`,
                ...this.getActionCode(variableName),
                `${variableName}.${this.getLayoutCode()}`
            ]
    }

    getToolbarAttrs(){

        const toolBarAttrs = super.getToolbarAttrs()


        return ({
            id: this.__id,
            action: this.state.attrs.action,
            buttonLabel: this.state.attrs.buttonLabel,
            widgetName: toolBarAttrs.widgetName,
            size: toolBarAttrs.size,

            ...this.state.attrs,

        })
    }

    renderContent(){
        return (
            <div className="tw-w-flex tw-flex-col tw-w-full tw-h-full tw-rounded-md 
                            tw-border tw-border-solid tw-border-gray-400 tw-overflow-hidden">
                <div className="tw-p-2 tw-w-full tw-flex tw-place-content-center tw-place-items-center tw-h-full tw-text-center" 
                        ref={this.styleAreaRef}
                        style={this.getInnerRenderStyling()}>
                    {/* {this.props.children} */}
                    <div className="tw-text-sm" style={{color: this.getAttrValue("styling.foregroundColor")}}>
                        {this.getAttrValue("buttonLabel")}
                    </div>
                </div>
            </div>
        )
    }

}


export default Button