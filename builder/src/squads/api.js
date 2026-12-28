// The dev server forwards /conscientia to the Conscientia server (see webpack.config.js)
export const API = "/conscientia/api"

export async function request(path, body, method=body ? "POST" : "GET"){
    let response
    try {
        response = await fetch(API + path, {
            method,
            ...(body && {headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)})
        })
    } catch {
        throw new Error("Could not reach Conscientia.")
    }

    const data = await response.json().catch(() => null)
    if (!data) throw new Error("Could not reach Conscientia. Start it with python server.py, then try again.")
    if (!response.ok) {
        const {detail} = data
        const refuse = (text) => { throw Object.assign(new Error(text), {status: response.status}) }
        // FastAPI lists the fields it refused
        if (Array.isArray(detail)) refuse(detail.map(({loc, msg}) => `${loc.slice(1).join(" ")}: ${msg}`).join("; "))
        refuse(typeof detail === "string" ? detail : "Conscientia refused the request.")
    }
    return data
}
