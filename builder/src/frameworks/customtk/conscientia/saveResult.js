import { ACTIONS, NO_ACTION } from "../../../buttonActions/actions"
import Button from "../widgets/button"


/**
 * a button that saves the last answer of a chat agent or part
 */
class SaveResult extends Button{

    static widgetType = "save_result"
    static displayName = "Save result"

    constructor(props) {
        super(props)
        const {action, buttonLabel} = this.state.attrs
        this.state = {
            ...this.state,
            size: {width: 110, height: 40},
            widgetName: "Save result",
            attrs: {
                ...this.state.attrs,
                action: {...action, value: {...NO_ACTION, kind: "save_answer"}},
                buttonLabel: {...buttonLabel, value: ACTIONS.save_answer.label}
            }
        }
    }
}


export default SaveResult
