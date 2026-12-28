import type {
    Card,
    DashboardSummary,
    HealthStatus,
    Merchant,
    PaymentScheme,
    Transaction,
} from "../types/payment"

const API_BASE_URL = "/api/backend/api/v1"

async function request<T>(
    endpoint: string,
    options: RequestInit = {},
): Promise<T> {
    const response = await fetch(
        `${API_BASE_URL}${endpoint}`,
        {
            ...options,
            headers: {
                "Content-Type": "application/json",
                ...options.headers,
            },
        },
    )

    if (!response.ok) {
        let message =
            `API request failed with status ${response.status}`

        try {
            const errorBody =
                await response.json()

            if (
                typeof errorBody.detail ===
                "string"
            ) {
                message =
                    errorBody.detail
            }
        } catch {
            // Keep the default message.
        }

        throw new Error(message)
    }

    return response.json() as Promise<T>
}

/* ============================================================================
   Health
   ============================================================================ */

export async function getHealth(): Promise<HealthStatus> {
    const response =
        await fetch("/api/backend/")

    if (!response.ok) {
        throw new Error(
            "Payment gateway is unavailable",
        )
    }

    const data =
        await response.json()

    return {
        gateway: {
            status: "operational",
            message:
                data.message ??
                "Payment gateway is running",
        },
    }
}

/* ============================================================================
   Dashboard
   ============================================================================ */

export async function getDashboardSummary(): Promise<DashboardSummary> {
    return request<DashboardSummary>(
        "/dashboard/summary",
    )
}

/* ============================================================================
   Transactions
   ============================================================================ */

export async function getTransactions(): Promise<Transaction[]> {
    return request<Transaction[]>(
        "/transactions",
    )
}

export async function getTransaction(
    transactionId: string,
): Promise<Transaction> {
    return request<Transaction>(
        `/transactions/${transactionId}`,
    )
}

/* ============================================================================
   Transaction Lifecycle
   ============================================================================ */

export type AuthorizeTransactionRequest = {
    card_id: string
    amount: number
    merchant_id: string
}

export type AuthorizeTransactionResponse = {
    transaction_id: string
    status: Transaction["status"]
    authorized_amount?: number
    decline_reason?: string | null
}

export type AuthorizationRequestMetadata = {
    idempotencyKey: string
    correlationId: string
}

export async function authorizeTransaction(
    data: AuthorizeTransactionRequest,
    metadata?: AuthorizationRequestMetadata,
): Promise<AuthorizeTransactionResponse> {
    const headers: Record<string, string> = {}

    if (metadata?.idempotencyKey) {
        headers["Idempotency-Key"] = metadata.idempotencyKey
    }

    if (metadata?.correlationId) {
        headers["X-Correlation-ID"] = metadata.correlationId
    }

    return request<AuthorizeTransactionResponse>(
        "/transactions/authorize",
        {
            method: "POST",
            headers,
            body: JSON.stringify(data),
        },
    )
}

export type CaptureTransactionRequest = {
    capture_amount: number
}

export type CaptureTransactionResponse = {
    transaction_id: string
    status: Transaction["status"]
    captured_amount: number
}

export async function captureTransaction(
    transactionId: string,
    data: CaptureTransactionRequest,
    idempotencyKey?: string,
): Promise<CaptureTransactionResponse> {
    return request<CaptureTransactionResponse>(
        `/transactions/${transactionId}/capture`,
        {
            method: "POST",
            headers: idempotencyKey
                ? { "Idempotency-Key": idempotencyKey }
                : undefined,
            body: JSON.stringify(data),
        },
    )
}

export type SettleTransactionResponse = {
    transaction_id: string
    status: Transaction["status"]
    settled_at?: string
}

export async function settleTransaction(
    transactionId: string,
    idempotencyKey?: string,
): Promise<SettleTransactionResponse> {
    return request<SettleTransactionResponse>(
        `/transactions/${transactionId}/settle`,
        {
            method: "POST",
            headers: idempotencyKey
                ? { "Idempotency-Key": idempotencyKey }
                : undefined,
        },
    )
}

export type RefundTransactionRequest = {
    refund_amount: number
}

export type RefundTransactionResponse = {
    transaction_id: string
    refund_id: string
    status: Transaction["status"]
    remaining_balance: number
}

export async function refundTransaction(
    transactionId: string,
    data: RefundTransactionRequest,
    idempotencyKey?: string,
): Promise<RefundTransactionResponse> {
    return request<RefundTransactionResponse>(
        `/transactions/${transactionId}/refund`,
        {
            method: "POST",
            headers: idempotencyKey
                ? { "Idempotency-Key": idempotencyKey }
                : undefined,
            body: JSON.stringify(data),
        },
    )
}

/* ============================================================================
   Cards
   ============================================================================ */

export async function getCards(): Promise<Card[]> {
    return request<Card[]>("/cards")
}

export async function getCard(cardId: string): Promise<Card> {
    return request<Card>(`/cards/${encodeURIComponent(cardId)}`)
}

export async function updateCardStatus(
    cardId: string,
    status: Card["status"],
): Promise<Card> {
    return request<Card>(`/cards/${encodeURIComponent(cardId)}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
    })
}

export type CreateCardRequest = {
    cardholder_name: string
    network: Card["network"]
    initial_balance: number
    expiry_date: string
}

export async function createCard(
    data: CreateCardRequest,
): Promise<Card> {
    return request<Card>("/cards", {
        method: "POST",
        body: JSON.stringify(data),
    })
}
/* ============================================================================
   Merchants
   ============================================================================ */

export type CreateMerchantRequest = {
    merchant_id: string
    name: string
    status?: Merchant["status"]
}

export type UpdateMerchantRequest = {
    name?: string
    status?: Merchant["status"]
}

export async function getMerchants(): Promise<Merchant[]> {
    return request<Merchant[]>("/merchants")
}

export async function createMerchant(data: CreateMerchantRequest): Promise<Merchant> {
    return request<Merchant>("/merchants", {
        method: "POST",
        body: JSON.stringify(data),
    })
}

export async function updateMerchant(
    merchantId: string,
    data: UpdateMerchantRequest,
): Promise<Merchant> {
    return request<Merchant>(`/merchants/${encodeURIComponent(merchantId)}`, {
        method: "PATCH",
        body: JSON.stringify(data),
    })
}

/* ============================================================================
   Payment Schemes
   ============================================================================ */

export async function getPaymentSchemes(filters?: { card_type?: "DEBIT" | "CREDIT"; network?: string }): Promise<PaymentScheme[]> {
    const params = new URLSearchParams()
    if (filters?.card_type) params.set("card_type", filters.card_type)
    if (filters?.network) params.set("network", filters.network)
    const query = params.toString()
    return request<PaymentScheme[]>(`/schemes${query ? `?${query}` : ""}`)
}

export async function getPaymentScheme(schemeId: string): Promise<PaymentScheme> {
    return request<PaymentScheme>(`/schemes/${encodeURIComponent(schemeId)}`)
}
