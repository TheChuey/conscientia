import { useEffect, useState } from "react"

import { Input, Select } from "antd"

import { useWidgetContext } from "../canvas/context/widgetContext"
import { fetchConscientiaParts } from "../frameworks/customtk/conscientia/parts"
import { ACTIONS, canTake, whatIsMissing } from "./actions"

const GROUPS = {conversation: "Chat agent or part", files: "File Manager", "": "Other"}

const CHOICES = [
    {value: "", label: "Nothing"},
    ...Object.entries(GROUPS).map(([needs, label]) => ({
        label, 
        options: Object.entries(ACTIONS).filter(([, action]) => action.needs === needs).map(([value, action]) => ({value, label: action.label}))
    }))
]

const Choice = ({label, ...props}) => (
    <label className="tw-flex tw-flex-col tw-gap-1">
        <span>{label}</span>
        <Select aria-label={label} {...props} />
    </label>
)

const Warning = ({children}) => <span className="tw-text-orange-700">{children}</span>


/**
 * the part to run and the widgets of the window it reads and fills
 */
function PartFields({value, widgets, change}){

    const [parts, setParts] = useState([])
    const [failed, setFailed] = useState(false)

    useEffect(() => {
        let open = true
        fetchConscientiaParts().then(found => open && setParts(found.filter(part => part.widgetClass)), () => open && setFailed(true))
        return () => { open = false }
    }, [])

    // a box is known by its variable name in the exported code
    const boxes = (type) => widgets.filter(widget => widget.constructor.widgetType === type)
                                    .map(widget => ({value: widget.getVariableName(), label: widget.getWidgetName()}))
    const entries = boxes("entry"), texts = boxes("Text")
    const gone = [[value.question, entries], [value.input, entries], [value.output, texts]]
                    .filter(([name, options]) => name && !options.some(option => option.value === name)).map(([name]) => name)
    const box = (key, label, options, placeholder) => 
        <Choice label={label} value={value[key] || null} options={options} placeholder={placeholder} notFoundContent={placeholder}
                onChange={(name) => change({[key]: name})} />

    return (
        <>
            <Choice label="Part" showSearch optionFilterProp="label" value={value.part || null} placeholder="Choose a part"
                    options={parts.map(({id, name}) => ({value: id, label: name}))} onChange={(part) => change({part})} />
            {failed && <Warning>Could not load the parts. Is Conscientia running?</Warning>}
            {box("question", "Read the question from", entries, "Add an Entry widget first")}
            {box("input", "Read the file or address from", entries, "Add an Entry widget first")}
            {box("output", "Show the result in", texts, "Add a Text widget first")}
            {gone.length > 0 && <Warning>The window has no box named {gone.join(", ")} any more.</Warning>}
        </>
    )
}


/**
 * what happens when the button is pushed
 */
function ActionSettings({value, onChange}){

    const {widgetRefs} = useWidgetContext()
    const widgets = Object.values(widgetRefs.current).map(ref => ref.current).filter(Boolean)

    const needs = ACTIONS[value.kind]?.needs
    const names = needs ? widgets.filter(widget => canTake(needs, widget)).map(widget => widget.getWidgetName()) : []
    const twice = names.find((name, index) => names.indexOf(name) !== index)
    const what = needs === "files" ? "File Manager" : "Chat agent or part"

    const change = (part) => onChange({...value, ...part})
    const missing = whatIsMissing(value)

    return (
        <div className="tw-flex tw-flex-col tw-gap-3 tw-text-sm">
            <Choice label="When pushed" value={value.kind} options={CHOICES} listHeight={400} 
                    onChange={(kind) => change({kind, target: "auto"})} />

            {value.kind === "send" && 
                <label className="tw-flex tw-flex-col tw-gap-1">
                    <span>Message</span>
                    <Input.TextArea aria-label="Message" value={value.text} autoSize={{minRows: 2, maxRows: 8}} maxLength={4000} 
                                    placeholder="Summarize this file" onChange={(e) => change({text: e.target.value})} />
                    <span className="tw-text-gray-600">The file clicked in the File Manager goes along.</span>
                </label>}

            {value.kind === "web_page" && 
                <label className="tw-flex tw-flex-col tw-gap-1">
                    <span>Address</span>
                    <Input aria-label="Address" value={value.link} maxLength={2000} placeholder="https://" onChange={(e) => change({link: e.target.value})} />
                </label>}

            {value.kind === "part" && <PartFields value={value} widgets={widgets} change={change} />}

            {needs && 
                <Choice label="Which one" value={value.target} onChange={(target) => change({target})}
                        options={[{value: "auto", label: `The first ${what}`}, ...[...new Set(names)].map(name => ({value: name, label: name}))]} />}

            {missing && <Warning>{missing}</Warning>}
            {needs && names.length === 0 && <Warning>Add a {what} to the window for this button to work on.</Warning>}
            {names.length > 0 && value.target !== "auto" && !names.includes(value.target) && 
                <Warning>The window has no {what} named {value.target}.</Warning>}
            {twice && <Warning>Two widgets are named {twice}. The button uses the first one, unless you rename one.</Warning>}
        </div>
    )
}


export default ActionSettings
