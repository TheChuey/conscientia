import { Select, Button, Segmented, Tooltip } from "antd"
import { DownloadOutlined, EyeOutlined, StopOutlined } from "@ant-design/icons"
import FrameWorks from "../constants/frameworks"
import AppearanceControls from "./appearanceControls"
import DesignControls from "../designs/designControls"
import SquadTester from "./squadTester"


const items = [
    {
        value: FrameWorks.TKINTER,
        label: 'tkinter',
    },
    {
        value: FrameWorks.CUSTOMTK,
        label: 'customtk',
    },
]


function Header({projectName, onProjectNameChange, designs, framework, onFrameworkChange,
                 onExportClick, preview, view, onViewChange, squadMenu, className=''}){


    return (
        <div className={`tw-w-full tw-bg-primaryBg tw-gap-2 tw-overflow-x-auto tw-p-2 tw-flex tw-place-items-center
                             ${className||''}`}>

            <div className="tw-flex tw-gap-2 tw-place-items-center tw-shrink-0 tw-whitespace-nowrap">
                <SquadTester {...squadMenu} showTest={view === "window"} />
                <Segmented value={view} onChange={onViewChange}
                            options={[{value: "window", label: "Window"}, {value: "squad", label: "Squad"}]} />
            </div>
            <div className="tw-ml-auto tw-flex tw-gap-2 tw-place-items-center tw-shrink-0 tw-whitespace-nowrap">
                <AppearanceControls />
                {view === "window" && <>
                    <Select value={framework} options={items} onChange={onFrameworkChange} disabled={designs.busy} aria-label="Framework"
                            className="tw-min-w-[110px]" />
                    <DesignControls designs={designs} name={projectName} onNameChange={onProjectNameChange} />
                    {preview.active 
                        ? <Button danger icon={<StopOutlined />} onClick={preview.stop}>Stop preview</Button>
                        : <Tooltip title="Run this design as a real window. It updates while you change the design.">
                            <Button type="primary" icon={<EyeOutlined />} loading={preview.starting} onClick={preview.start}>Preview</Button>
                        </Tooltip>}
                    <Button icon={<DownloadOutlined />} onClick={onExportClick}>Export code</Button>
                </>}
            </div>

        </div>
    )

} 

export default Header