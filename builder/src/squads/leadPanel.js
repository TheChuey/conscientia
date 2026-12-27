import { Button, Input, Select, Tabs } from "antd"
import { ArrowDownOutlined, ArrowUpOutlined, DeleteOutlined, PlusOutlined } from "@ant-design/icons"

import { missingArrows, nodeName } from "./model"
import { Field } from "./nodePanel"


/**
 * the ordered list of what the Lead has to do, one box for each step
 */
function LeadSteps({squad, onChange, onConnect}){

    const {steps} = squad.lead
    const members = Object.values(squad.members).map(({id, name}) => ({value: id, label: name}))
    const missing = missingArrows(squad)

    const setSteps = (changed) => onChange({steps: changed})
    const edit = (index, update) => setSteps(steps.map((step, at) => at === index ? {...step, ...update} : step))

    const move = (index, to) => {
        const changed = [...steps]
        const [step] = changed.splice(index, 1)
        changed.splice(to, 0, step)
        setSteps(changed)
    }

    return (
        <div className="tw-flex tw-flex-col tw-gap-3">
            <span className="tw-text-sm tw-text-gray-600">The Lead is told to do these in this order, one at a time.</span>

            {steps.map((step, index) => (
                <div key={index} className="tw-flex tw-flex-col tw-gap-2 tw-p-2 tw-rounded-md tw-bg-white tw-border-solid tw-border-[1px] tw-border-gray-300"
                        data-step={index + 1}>
                    <div className="tw-flex tw-gap-1 tw-place-items-center">
                        <b className="tw-w-[20px]">{index + 1}</b>
                        <Select size="small" className="tw-flex-1 tw-min-w-0" value={step.member || undefined} placeholder="Who does it" 
                                aria-label={`Who does step ${index + 1}`} allowClear options={members} 
                                onChange={(member) => edit(index, {member: member || ""})} />
                        <Button size="small" icon={<ArrowUpOutlined />} aria-label={`Move step ${index + 1} up`} 
                                disabled={index === 0} onClick={() => move(index, index - 1)} />
                        <Button size="small" icon={<ArrowDownOutlined />} aria-label={`Move step ${index + 1} down`} 
                                disabled={index === steps.length - 1} onClick={() => move(index, index + 1)} />
                        <Button size="small" danger icon={<DeleteOutlined />} aria-label={`Remove step ${index + 1}`} 
                                onClick={() => setSteps(steps.filter((_, at) => at !== index))} />
                    </div>
                    <Input.TextArea autoSize={{minRows: 1, maxRows: 5}} value={step.text} placeholder="What should be done?" 
                                    aria-label={`Step ${index + 1}`} onChange={(e) => edit(index, {text: e.target.value})} />
                </div>
            ))}

            <Button icon={<PlusOutlined />} onClick={() => setSteps([...steps, {member: "", text: ""}])}>Add step</Button>

            {missing.length > 0 && 
                <div role="alert" className="tw-text-sm tw-p-2 tw-rounded-md tw-bg-orange-50 tw-border-solid tw-border-[1px] tw-border-orange-300
                                                tw-flex tw-flex-col tw-gap-2">
                    <span>The Lead can only go where an arrow leads, and these are missing:</span>
                    {missing.map(([from, to]) => <b key={`${from} ${to}`}>{nodeName(squad, from)} → {nodeName(squad, to)}</b>)}
                    <Button size="small" onClick={() => onConnect(missing)}>Add these arrows</Button>
                </div>}
        </div>
    )
}


/**
 * the Lead's description and its steps
 */
function LeadPanel({squad, tab="description", onTabChange, onChange, onConnect}){

    const {lead} = squad

    return (
        <div className="tw-flex tw-flex-col">
            <div className="tw-text-lg tw-font-medium">Lead</div>
            <Tabs size="small" activeKey={tab} onChange={onTabChange} items={[
                {
                    key: "description", 
                    label: "Description",
                    children: (
                        <div className="tw-flex tw-flex-col tw-gap-3">
                            <Field label="Name">
                                <Input value={lead.name} onChange={(e) => onChange({name: e.target.value})} />
                            </Field>
                            <Field label="What should this Lead do?">
                                <Input.TextArea rows={14} className="long-input" value={lead.prompt} onChange={(e) => onChange({prompt: e.target.value})} />
                            </Field>
                            <Field label="Model">
                                <Input value={lead.model} placeholder="Conscientia's default" onChange={(e) => onChange({model: e.target.value})} />
                            </Field>
                        </div>
                    )
                },
                {key: "steps", label: `Steps (${lead.steps.length})`, children: <LeadSteps squad={squad} onChange={onChange} onConnect={onConnect} />}
            ]} />
        </div>
    )
}


export default LeadPanel
