export const config = { runtime: "edge" }

declare const process: {
    env: {
        PAYGUARD_API_ORIGIN?: string
        PAYGUARD_API_KEY?: string
    }
}

const BACKEND_PREFIX = "/api/backend"

export default async function handler(request: Request): Promise<Response> {
    const backendOrigin = process.env.PAYGUARD_API_ORIGIN?.trim()
    const apiKey = process.env.PAYGUARD_API_KEY?.trim()
    if (!backendOrigin || !apiKey) {
        return new Response("Backend proxy is not configured", { status: 503 })
    }

    let backendUrl: URL
    try {
        backendUrl = new URL(backendOrigin)
    } catch {
        return new Response("Backend origin is invalid", { status: 500 })
    }
    if (backendUrl.protocol !== "https:" && backendUrl.hostname !== "localhost") {
        return new Response("Backend origin must use HTTPS", { status: 500 })
    }

    const incomingUrl = new URL(request.url)
    if (!incomingUrl.pathname.startsWith(BACKEND_PREFIX)) {
        return new Response("Not found", { status: 404 })
    }
    if (request.method !== "GET" && request.method !== "POST") {
        return new Response("Method not allowed", { status: 405, headers: { Allow: "GET, POST" } })
    }

    const origin = request.headers.get("origin")
    if (origin) {
        try {
            if (new URL(origin).origin !== incomingUrl.origin) {
                return new Response("Cross-origin request rejected", { status: 403 })
            }
        } catch {
            return new Response("Invalid request origin", { status: 403 })
        }
    }

    const upstreamUrl = new URL(
        incomingUrl.pathname.slice(BACKEND_PREFIX.length) + incomingUrl.search,
        backendUrl,
    )
    const headers = new Headers()
    const contentType = request.headers.get("content-type")
    if (contentType) headers.set("content-type", contentType)
    headers.set("X-API-Key", apiKey)

    try {
        const upstream = await fetch(upstreamUrl, {
            method: request.method,
            headers,
            body: request.method === "POST" ? request.body : undefined,
            cache: "no-store",
        })
        const responseHeaders = new Headers()
        const upstreamContentType = upstream.headers.get("content-type")
        if (upstreamContentType) responseHeaders.set("content-type", upstreamContentType)
        responseHeaders.set("Cache-Control", "no-store")
        return new Response(await upstream.arrayBuffer(), {
            status: upstream.status,
            headers: responseHeaders,
        })
    } catch {
        return new Response("Payment API is unavailable", { status: 502 })
    }
}
