import { useEffect, useMemo, useRef, useState } from "react"
import { getPaymentScheme, getPaymentSchemes } from "../services/api"
import type { PaymentScheme, SchemeCardType } from "../types/payment"

export default function PaymentSchemes() {
    const [schemes, setSchemes] = useState<PaymentScheme[]>([])
    const [selected, setSelected] = useState<PaymentScheme | null>(null)
    const [cardType, setCardType] = useState<"ALL" | SchemeCardType>("ALL")
    const [network, setNetwork] = useState("ALL")
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)
    const detailPanelRef = useRef<HTMLElement | null>(null)

    useEffect(() => {
        let mounted = true
        setLoading(true)
        getPaymentSchemes()
            .then((items) => { if (mounted) setSchemes(items) })
            .catch((err: unknown) => { if (mounted) setError(err instanceof Error ? err.message : "Unable to load payment schemes.") })
            .finally(() => { if (mounted) setLoading(false) })
        return () => { mounted = false }
    }, [])

    const networks = useMemo(() => Array.from(new Set(schemes.map((item) => item.network_code))).sort(), [schemes])
    const visible = schemes.filter((item) =>
        (cardType === "ALL" || item.card_type === cardType) &&
        (network === "ALL" || item.network_code === network)
    )

    useEffect(() => {
        if (selected) {
            detailPanelRef.current?.scrollIntoView({ behavior: "smooth", block: "start" })
        }
    }, [selected])

    const openDetails = async (schemeId: string) => {
        try {
            setError(null)
            setSelected(await getPaymentScheme(schemeId))
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to load scheme details.")
        }
    }

    return (
        <div className="cards-page schemes-page">
            <section className="cards-page-header">
                <div>
                    <h2>Payment Scheme Catalogue</h2>
                    <p>India-first synthetic debit and credit scheme profiles, designed for future regional expansion.</p>
                </div>
                <span className="merchant-count">{schemes.length} configured schemes</span>
            </section>

            <section className="panel scheme-intro">
                <div>
                    <span className="panel-eyebrow">CATALOGUE SCOPE</span>
                    <h3>Networks and card products are modelled separately</h3>
                    <p>Visa Debit and Visa Credit are separate scheme configurations. The same applies to Mastercard and RuPay. These records describe simulated capabilities, not live network connectivity or certification.</p>
                </div>
                <div className="scheme-summary">
                    <div><strong>{schemes.filter((item) => item.card_type === "DEBIT").length}</strong><span>Debit profiles</span></div>
                    <div><strong>{schemes.filter((item) => item.card_type === "CREDIT").length}</strong><span>Credit profiles</span></div>
                    <div><strong>{networks.length}</strong><span>Networks</span></div>
                </div>
            </section>

            {error && <div className="dashboard-error"><div><strong>Payment scheme request failed</strong><p>{error}</p></div></div>}

            <section className="panel scheme-catalog-panel">
                <div className="scheme-toolbar">
                    <label>Card type
                        <select value={cardType} onChange={(event) => setCardType(event.target.value as "ALL" | SchemeCardType)}>
                            <option value="ALL">All types</option><option value="DEBIT">Debit</option><option value="CREDIT">Credit</option>
                        </select>
                    </label>
                    <label>Network
                        <select value={network} onChange={(event) => setNetwork(event.target.value)}>
                            <option value="ALL">All networks</option>
                            {networks.map((item) => <option key={item} value={item}>{item}</option>)}
                        </select>
                    </label>
                    <span aria-live="polite" aria-atomic="true">{visible.length} {visible.length === 1 ? "result" : "results"}</span>
                </div>

                {loading ? <div className="scheme-state">Loading payment schemes...</div> :
                    visible.length === 0 ? <div className="scheme-state">No schemes match these filters.</div> :
                    <div className="scheme-grid">
                        {visible.map((scheme) => (
                            <article className="scheme-card" key={scheme.scheme_id}>
                                <div className="scheme-card-top">
                                    <span className="scheme-network">{scheme.network_code}</span>
                                    <div className="scheme-card-badges"><span className={`scheme-type ${scheme.card_type.toLowerCase()}`}>{scheme.card_type}</span><span className={`scheme-status ${scheme.status.toLowerCase()}`}>{scheme.status}</span></div>
                                </div>
                                <h3>{scheme.scheme_name}</h3>
                                <p>{scheme.market_scope === "GLOBAL" ? "Global profile" : `Primary market: ${scheme.primary_region}`}</p>
                                <div className="scheme-card-meta">
                                    <span>{scheme.funding_model === "BANK_ACCOUNT" ? "Bank account funding" : "Credit line funding"}</span>
                                    <span>{scheme.supports_international ? "International capability" : "Domestic profile"}</span>
                                </div>
                                <button type="button" className="text-button" onClick={() => void openDetails(scheme.scheme_id)}>View configuration →</button>
                            </article>
                        ))}
                    </div>
                }
            </section>

            {selected && (
                <section ref={detailPanelRef} className="panel scheme-detail-panel" tabIndex={-1}>
                    <div className="panel-header">
                        <div><h2>{selected.scheme_name}</h2><p>Read-only synthetic scheme configuration.</p></div>
                        <button type="button" className="text-button" onClick={() => setSelected(null)}>Close</button>
                    </div>
                    <div className="scheme-detail-grid">
                        <div><span>Scheme ID</span><strong>{selected.scheme_id}</strong></div>
                        <div><span>Network</span><strong>{selected.network_code}</strong></div>
                        <div><span>Card type</span><strong>{selected.card_type}</strong></div>
                        <div><span>Market scope</span><strong>{selected.market_scope}</strong></div>
                        <div><span>Primary region</span><strong>{selected.primary_region}</strong></div>
                        <div><span>Funding model</span><strong>{selected.funding_model}</strong></div>
                        <div><span>Status</span><strong><span className={`scheme-status ${selected.status.toLowerCase()}`}>{selected.status}</span></strong></div>
                        <div><span>Domestic support</span><strong>{selected.supports_domestic ? "Configured" : "Not configured"}</strong></div>
                        <div><span>International support</span><strong>{selected.supports_international ? "Configured" : "Not configured"}</strong></div>
                    </div>
                    <div className="scheme-configuration">
                        <h3>Configuration notes</h3>
                        <p>{selected.configuration.notes ?? "No additional notes."}</p>
                        <h3>Supported simulated transaction types</h3>
                        <div className="scheme-tags">{(selected.configuration.transaction_types ?? []).map((item) => <span key={item}>{item}</span>)}</div>
                    </div>
                </section>
            )}
        </div>
    )
}
