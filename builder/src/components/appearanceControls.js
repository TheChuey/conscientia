import { MoonOutlined, SunOutlined } from "@ant-design/icons"
import { Button, Space, Tooltip } from "antd"

import { TEXT_SIZES, useAppearance } from "../contexts/appearanceContext"


/**
 * the text size of the side panels, and the switch between day and night mode
 */
function AppearanceControls(){

    const {dark, setDark, textSize, setTextSize} = useAppearance()

    const step = TEXT_SIZES.indexOf(textSize)
    const modeLabel = dark ? "Day mode" : "Night mode"

    return (
        <>
            <Space.Compact>
                <Tooltip title="Smaller text in the side panels">
                    <Button aria-label="Smaller text" disabled={step === 0} onClick={() => setTextSize(TEXT_SIZES[step - 1])}>
                        <span className="tw-text-xs">A</span>
                    </Button>
                </Tooltip>
                <Tooltip title="Larger text in the side panels">
                    <Button aria-label="Larger text" disabled={step === TEXT_SIZES.length - 1} onClick={() => setTextSize(TEXT_SIZES[step + 1])}>
                        <span className="tw-text-lg">A</span>
                    </Button>
                </Tooltip>
            </Space.Compact>
            <Tooltip title={modeLabel}>
                <Button className="tw-shrink-0" aria-label={modeLabel} icon={dark ? <SunOutlined /> : <MoonOutlined />} onClick={() => setDark(!dark)} />
            </Tooltip>
        </>
    )
}


export default AppearanceControls
