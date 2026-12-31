import { useEffect, useRef, useState } from "react"

import { request } from "../squads/api"

const TURNS = "/chat-agents/turns"
const CHECK_EVERY = 400 // ms

const wait = () => new Promise(resolve => setTimeout(resolve, CHECK_EVERY))
const isBusy = (turn) => turn?.state === "running" || turn?.state === "asking"


/**
 * sends an agent one message and follows its work
 */
function useTurn(){

    const [turn, setTurn] = useState(null) // the status that Conscientia gives, null when nothing runs
    const open = useRef(true)

    useEffect(() => {
        open.current = true
        return () => { open.current = false }
    }, [])

    /**
     * @returns {Promise<object | null>} - how it ended, null if the panel was closed before that
     */
    const run = async (body) => {
        let status = {state: "running"}
        setTurn(status)
        try {
            status = await request(TURNS, body)
            while (isBusy(status) && open.current) {
                setTurn(status)
                await wait()
                status = await request(`${TURNS}/${status.id}`)
            }
            if (!open.current) {
                if (isBusy(status)) request(`${TURNS}/${status.id}`, undefined, "DELETE").catch(() => {})
                return null
            }
        } catch (err) {
            status = {state: "failed", error: err.message, tools_used: [], tools_left_out: []}
        }
        setTurn(null)
        return status
    }

    // an error here means that the turn just ended, which the next check shows
    const stop = () => turn?.id && request(`${TURNS}/${turn.id}`, undefined, "DELETE").catch(() => {})
    const answer = (allow) => {
        const {id, question} = turn
        setTurn({...turn, state: "running", question: null})
        request(`${TURNS}/${id}/answer`, {question_id: question.id, allow}).catch(() => {})
    }

    return {turn, run, stop, answer}
}


export default useTurn
