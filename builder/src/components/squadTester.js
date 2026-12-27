import { useEffect, useState } from "react"

import { Button, Drawer, Select } from "antd"
import { ExperimentOutlined } from "@ant-design/icons"

import RunReport from "../squads/runReport"
import TestRuns from "../squads/testRuns"
import useSquadRun from "../squads/useSquadRun"


/**
 * the menu of Conscientia squads, with a panel to test the chosen one
 */
function SquadTester({squads, squadId, onSquadChange, onOpenMenu, onShowRun, error, showTest=true}){

    const [open, setOpen] = useState(false)
    const [query, setQuery] = useState("")
    const squadRun = useSquadRun()

    const squad = squads.find(({id}) => id === squadId)

    // the last result belongs to the squad that was chosen before
    // eslint-disable-next-line react-hooks/exhaustive-deps
    useEffect(squadRun.reset, [squadId])

    return (
        <>
            <Select aria-label="Squad"
                    className="tw-min-w-[210px]"
                    placeholder="Choose a squad"
                    value={squad?.id}
                    options={squads.map(({id, name}) => ({value: id, label: name}))}
                    onChange={(id) => onSquadChange(id)}
                    onDropdownVisibleChange={(visible) => visible && onOpenMenu()}
                    notFoundContent={error || "No squads yet"}
                    disabled={squadRun.running} />
            {showTest && 
                <Button icon={<ExperimentOutlined />} disabled={!squad} onClick={() => setOpen(true)}>Test squad</Button>}
            <TestRuns squads={squads} squadId={squadId} onShowOnDrawing={onShowRun} />

            <Drawer title={squad?.name} open={open} onClose={() => setOpen(false)} width="min(760px, 92vw)">
                <div className="tw-flex tw-flex-col tw-gap-3">
                    <span className="tw-text-gray-600">{squad?.description}</span>
                    <RunReport query={query} onQueryChange={setQuery} squadRun={squadRun}
                                onRun={() => squadRun.run(squadId, query)} />
                </div>
            </Drawer>
        </>
    )
}


export default SquadTester
