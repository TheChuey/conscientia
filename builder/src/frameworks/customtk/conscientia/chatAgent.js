import { message } from "antd"

import Tools from "../../../canvas/constants/tools"
import AgentPanel from "../../../chatAgents/agentPanel"
import { addTool, draggedTool, hasTool } from "../../../chatAgents/tools"
import { convertObjectToKeyValueString, removeKeyFromObject } from "../../../utils/common"
import { CustomTkBase } from "../widgets/base"
import ChatPreview, { CHAT_COLORS } from "./chatPreview"


const NEW_AGENT = {instructions: "", tools: [], model: "", folder: ""}


/**
 * a conversation with an agent that has its own instructions and tools
 */
class ChatAgent extends CustomTkBase{

    static widgetType = "conscientia_chat_agent"
    static displayName = "Chat agent"
    static toolbarWidth = 380

    static requiredImports = [...CustomTkBase.requiredImports, "import conscientia_client"]

    constructor(props) {
        super(props)

        this.droppableTags = null
        this.minSize = {width: 240, height: 220}

        const field = (key, label, value, maxLength) => ({
            label,
            tool: Tools.INPUT,
            toolProps: {placeholder: label, maxLength},
            value,
            onChange: (text) => this.setAttrValue(key, text)
        })

        this.state = {
            ...this.state,
            widgetName: "Chat agent",
            size: { width: 400, height: 340 },
            toolOver: false, // a tool is dragged over the widget
            attrs: {
                ...removeKeyFromObject("layout", this.state.attrs),
                title: field("title", "Title", "Chat agent", 100),
                greeting: field("greeting", "First message", "Hi! What can I do for you?", 500),
                agent: {
                    label: "Agent",
                    tool: Tools.CUSTOM,
                    Component: AgentPanel,
                    value: NEW_AGENT,
                    onChange: (agent) => this.setAttrValue("agent", agent)
                }
            }
        }
    }

    takesFiles = () => true

    componentDidMount(){
        super.componentDidMount()
        this.setAttrValue("styling.backgroundColor", "#2B2B2B")
        this.setWidgetInnerStyle("backgroundColor", "#2B2B2B")
    }

    generateCode(variableName, parent){
        const {instructions, tools, model, folder} = this.getAttrValue("agent")

        // a JSON text or list is also a Python one
        const config = convertObjectToKeyValueString({
            name: JSON.stringify(this.getWidgetName()),
            title: JSON.stringify(this.getAttrValue("title")),
            greeting: JSON.stringify(this.getAttrValue("greeting")),
            instructions: JSON.stringify(instructions),
            tools: JSON.stringify(tools),
            model: JSON.stringify(model),
            folder: JSON.stringify(folder),
            fg_color: JSON.stringify(this.getAttrValue("styling.backgroundColor")),
            width: Math.trunc(this.state.size.width),
            height: Math.trunc(this.state.size.height)
        })

        return [
            `${variableName} = conscientia_client.ChatAgentPanel(master=${parent}, ${config})`,
            `${variableName}.${this.getLayoutCode()}`
        ]
    }

    getToolbarAttrs(){
        const {id, widgetName, size} = super.getToolbarAttrs()
        const {agent, title, greeting} = this.state.attrs
        return {id, agent, title, greeting, widgetName, size, ...this.state.attrs}
    }

    handleToolOver = (event) => {
        if (!hasTool(event)) return
        event.preventDefault()
        event.stopPropagation()
        if (!this.state.toolOver) this.setState({toolOver: true})
    }

    handleToolDrop = (event) => {
        const tool = draggedTool(event)
        if (!tool) return
        event.preventDefault()
        event.stopPropagation()
        this.setState({toolOver: false})

        const agent = this.getAttrValue("agent")
        if (agent.tools.includes(tool)) return message.info(`This agent already has ${tool}.`)
        this.setAttrValue("agent", addTool(agent, tool))
        message.success(`The agent can now use ${tool}.`)
    }

    renderContent(){
        const {tools} = this.getAttrValue("agent")
        const greeting = this.getAttrValue("greeting")

        return (
            <ChatPreview title={this.getAttrValue("title")} messages={greeting ? [{text: greeting}] : []}
                            style={{...this.getInnerRenderStyling(), 
                                    ...(this.state.toolOver && {outline: `3px dashed ${CHAT_COLORS.mine}`})}}
                            onDragOver={this.handleToolOver} onDrop={this.handleToolDrop}
                            onDragLeave={() => this.state.toolOver && this.setState({toolOver: false})}>
                {/* only a note for the designer, the window doesn't show it */}
                <div className="tw-text-xs tw-text-center" style={{color: CHAT_COLORS.soft}}>
                    {tools.length ? `Tools: ${tools.join(", ")}` : "Drop tools here"}
                </div>
            </ChatPreview>
        )
    }
}


export default ChatAgent
