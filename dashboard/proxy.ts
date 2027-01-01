declare const process: {
    env: Record<string, string | undefined>
}

const BACKEND_PREFIX = "/api/backend"

function textResponse(message: string, status: number): Response {
    return new Response(message, {
        status,
        headers: { "Cache-Control": "no-store" },
    })
}

export default async function proxy(request: Request): Promise<Response> {
    const backendOrigin = process.env.PAYGUARD_API_ORIGIN?.trim()
    const apiKey = process.env.PAYGUARD_API_KEY?.trim()

    if (!backendOrigin || !apiKey) {
        return textResponse("Backend proxy is not configured", 503)
    }

    let backendUrl: URL
    try {
        backendUrl = new URL(backendOrigin)
    } catch {
        return textResponse("Backend origin is invalid", 500)
    }

    if (
        backendUrl.protocol !== "https:" &&
        backendUrl.hostname !== "localhost"
    ) {
        return textResponse("Backend origin must use HTTPS", 500)
    }

    const incomingUrl = new URL(request.url)
    if (
        incomingUrl.pathname !== BACKEND_PREFIX &&
        !incomingUrl.pathname.startsWith(`${BACKEND_PREFIX}/`)
    ) {
        return textResponse("Not found", 404)
    }

    if (!["GET", "POST", "PATCH"].includes(request.method)) {
        return new Response("Method not allowed", {
            status: 405,
            headers: { Allow: "GET, POST, PATCH", "Cache-Control": "no-store" },
        })
    }

    const origin = request.headers.get("origin")
    if (origin) {
        try {
            if (new URL(origin).origin !== incomingUrl.origin) {
                return textResponse("Cross-origin request rejected", 403)
            }
        } catch {
            return textResponse("Invalid request origin", 403)
        }
    }

    const upstreamPath = incomingUrl.pathname.slice(BACKEND_PREFIX.length)
    const upstreamUrl = new URL(
        `${upstreamPath || "/"}${incomingUrl.search}`,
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
            body: request.method === "GET" ? undefined : await request.arrayBuffer(),
            cache: "no-store",
        })

        const responseHeaders = new Headers()
        const upstreamContentType = upstream.headers.get("content-type")
        if (upstreamContentType) {
            responseHeaders.set("content-type", upstreamContentType)
        }
        responseHeaders.set("Cache-Control", "no-store")

        return new Response(await upstream.arrayBuffer(), {
            status: upstream.status,
            headers: responseHeaders,
        })
    } catch {
        return textResponse("Payment API is unavailable", 502)
    }
}
