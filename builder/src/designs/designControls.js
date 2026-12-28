import { useState } from "react"

import { DeleteOutlined, FolderOpenOutlined, PlusOutlined, SaveOutlined } from "@ant-design/icons"
import { Badge, Button, Input, Modal, Popconfirm, Tooltip } from "antd"

import { request } from "../squads/api"

const FRAMEWORK_NAMES = {customTk: "customtk", tkinter: "tkinter"}


/**
 * the name of the window design, with the buttons to save it and to open another one
 */
function DesignControls({designs, name, onNameChange}){

    const [listOpen, setListOpen] = useState(false)
    const [saved, setSaved] = useState(null)
    const [error, setError] = useState("")

    const {openId, dirty, busy} = designs

    const load = async () => {
        setError("")
        try {
            setSaved((await request("/window-designs")).designs)
        } catch (err) {
            setError(err.message)
        }
    }

    const showList = () => {
        setSaved(null)
        setListOpen(true)
        load()
    }

    const close = () => setListOpen(false)

    const remove = async (id) => {
        try {
            await designs.remove(id)
            await load()
        } catch (err) {
            setError(err.message)
        }
    }

    return (
        <>
            <Button icon={<FolderOpenOutlined />} onClick={showList} disabled={busy}>Designs</Button>
            <Input value={name} onChange={(e) => onNameChange(e.target.value)} placeholder="Name of the design" aria-label="Name of the design" 
                    maxLength={60} className="tw-w-[120px]" />
            <Tooltip title={dirty ? "This window has changes that are not saved" : ""}>
                <Badge dot={dirty}>
                    <Button icon={<SaveOutlined />} loading={busy} disabled={!name.trim()} onClick={designs.save}>Save</Button>
                </Badge>
            </Tooltip>

            <Modal title="Window designs" open={listOpen} onCancel={close} footer={null}>
                <div className="tw-flex tw-flex-col tw-gap-2">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => designs.startNew(close)}>New design</Button>
                    {error && <div role="alert" className="tw-text-red-600">{error}</div>}
                    {saved?.length === 0 && <div>No saved designs yet. Choose Save to keep the one on the canvas.</div>}
                    <div className="tw-flex tw-flex-col tw-gap-2 tw-max-h-[55vh] tw-overflow-y-auto">
                        {saved?.map(({id, name, framework, saved_at}) => (
                            <div key={id} data-design={id} className="tw-flex tw-gap-2 tw-place-items-center tw-p-2 tw-rounded-md tw-border-solid tw-border-[1px] tw-border-gray-300">
                                <div className="tw-flex-1 tw-min-w-0">
                                    <div className="tw-truncate tw-font-medium">{name}</div>
                                    <div className="tw-text-sm tw-text-gray-600">
                                        {FRAMEWORK_NAMES[framework]}, saved {new Date(saved_at).toLocaleString([], {dateStyle: "medium", timeStyle: "short"})}
                                        {id === openId && ", open now"}
                                    </div>
                                </div>
                                <Button onClick={() => designs.open(id, close)}>Open</Button>
                                <Popconfirm title={`Delete ${name}? It moves to library/.trash.`} okText="Delete" okButtonProps={{danger: true}} onConfirm={() => remove(id)}>
                                    <Button danger icon={<DeleteOutlined />} aria-label={`Delete ${name}`} />
                                </Popconfirm>
                            </div>
                        ))}
                    </div>
                </div>
            </Modal>
        </>
    )
}


export default DesignControls
