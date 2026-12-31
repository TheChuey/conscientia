import Tools from "../../../canvas/constants/tools"
import FilePreview from "../../../fileManager/filePreview"
import FileSettings from "../../../fileManager/fileSettings"
import { convertObjectToKeyValueString, removeKeyFromObject } from "../../../utils/common"
import { CustomTkBase } from "../widgets/base"


/**
 * the files of a folder, which hands the clicked one to a chat agent or part in the same window
 */
class FileManager extends CustomTkBase{

    static widgetType = "conscientia_file_manager"
    static displayName = "File Manager"
    static toolbarWidth = 340

    static requiredImports = [...CustomTkBase.requiredImports, "import conscientia_client"]

    constructor(props) {
        super(props)

        this.droppableTags = null
        this.minSize = {width: 190, height: 220}

        this.state = {
            ...this.state,
            widgetName: "File Manager",
            size: { width: 240, height: 340 },
            attrs: {
                ...removeKeyFromObject("layout", this.state.attrs),
                title: {
                    label: "Title",
                    tool: Tools.INPUT,
                    toolProps: {placeholder: "Title", maxLength: 100},
                    value: "Files",
                    onChange: (value) => this.setAttrValue("title", value)
                },
                files: {
                    label: "Files",
                    tool: Tools.CUSTOM,
                    Component: FileSettings,
                    value: {folder: "", feeds: "auto", dock: "left"},
                    onChange: (value) => this.setAttrValue("files", value)
                }
            }
        }
    }

    componentDidMount(){
        super.componentDidMount()
        this.setAttrValue("styling.backgroundColor", "#2B2B2B")
        this.setWidgetInnerStyle("backgroundColor", "#2B2B2B")
    }

    /**
     * @returns {"left" | "right" | ""} - the side it is fixed to. On the canvas itself there is nothing to fix it to
     */
    getDock(){
        return this.state.parentLayout ? this.getAttrValue("files").dock : ""
    }

    getDockStyle(){
        const dock = this.getDock()
        if (!dock) return {}
        return {
            position: "absolute", top: 0, height: "100%", minHeight: 0,
            left: dock === "left" ? 0 : "auto", right: dock === "right" ? 0 : "auto"
        }
    }

    getLayoutCode(){
        const place = {left: "place(relx=0, rely=0, relheight=1)", right: 'place(relx=1, rely=0, relheight=1, anchor="ne")'}
        return place[this.getDock()] || super.getLayoutCode()
    }

    generateCode(variableName, parent){
        const {folder, feeds} = this.getAttrValue("files")

        const config = convertObjectToKeyValueString({
            name: JSON.stringify(this.getWidgetName()),
            title: JSON.stringify(this.getAttrValue("title")),
            folder: JSON.stringify(folder),
            feeds: JSON.stringify(feeds),
            fg_color: JSON.stringify(this.getAttrValue("styling.backgroundColor")),
            width: Math.trunc(this.state.size.width),
            height: Math.trunc(this.state.size.height)
        })

        return [
            `${variableName} = conscientia_client.FileManagerPanel(master=${parent}, ${config})`,
            `${variableName}.${this.getLayoutCode()}`
        ]
    }

    getToolbarAttrs(){
        const {id, widgetName, size} = super.getToolbarAttrs()
        const {files, title} = this.state.attrs
        return {id, files, title, widgetName, size, ...this.state.attrs}
    }

    renderContent(){
        const style = {...this.getInnerRenderStyling(), ...(this.getDock() && {height: "100%", minHeight: 0})}
        return <FilePreview title={this.getAttrValue("title")} folder={this.getAttrValue("files").folder} style={style} />
    }
}


export default FileManager
