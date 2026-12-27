import { useEffect, useState } from "react"

import { Button, Modal } from "antd"

// The dev server forwards /conscientia to the Conscientia server (see webpack.config.js)
const STEPS_URL = "/conscientia/api/conscientia-steps"

async function get(url){
    const response = await fetch(url)
    if (response.status === 404)
        throw new Error("This copy of Conscientia can't list its steps yet. Update it, then reload.")
    if (!response.ok)
        throw new Error("Could not reach Conscientia. Start it with python server.py, then reload.")
    return response.json()
}


/**
 * lists the steps Conscientia runs in plain Python inside a squad, with the code of each
 */
function ConscientiaStepsContainer(){

    const [steps, setSteps] = useState([])
    const [error, setError] = useState("")
    const [code, setCode] = useState(null) // the step whose code is open

    const attempt = async (action) => {
        setError("")
        try {
            await action()
        } catch (err) {
            setError(err.message)
        }
    }

    const load = () => attempt(async () => setSteps((await get(STEPS_URL)).steps))

    const openCode = (step) => attempt(async () => setCode(await get(`${STEPS_URL}/${encodeURIComponent(step.id)}/code`)))

    useEffect(() => { load() }, [])

    return (
        <div className="tw-w-full tw-p-3 tw-flex tw-flex-col tw-gap-2 tw-text-sm">
            <span className="tw-text-gray-600">Steps run inside a squad, on the work of the agent before them.</span>

            {error && <div role="alert" className="tw-text-red-500">{error}</div>}

            {steps.map(step => (
                <div key={step.id} className="tw-p-3 tw-flex tw-flex-col tw-gap-1 tw-rounded-md tw-bg-white
                                                tw-border-solid tw-border-[1px] tw-border-gray-500 tw-shadow-md">
                    <span className="tw-text-black tw-text-lg">{step.name}</span>
                    <span className="tw-text-gray-700">{step.description}</span>
                    <Button size="small" onClick={() => openCode(step)}>View code</Button>
                </div>
            ))}

            <Button onClick={load}>Reload steps</Button>

            <Modal title={code?.name} open={code !== null} onCancel={() => setCode(null)} footer={null} width={900}>
                {code?.files.map(file => (
                    <div key={file.path}>
                        <div className="tw-font-medium">{file.path}</div>
                        <pre className="tw-max-h-[60vh] tw-overflow-auto tw-bg-gray-100 tw-p-2 tw-text-xs">{file.code}</pre>
                    </div>
                ))}
            </Modal>
        </div>
    )
}


export default ConscientiaStepsContainer
