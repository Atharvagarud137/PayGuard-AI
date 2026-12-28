import { useCallback, useEffect, useState } from "react"
import type { FormEvent } from "react"

import {
    createMerchant,
    getMerchants,
    updateMerchant,
} from "../services/api"
import type { Merchant, MerchantStatus } from "../types/payment"

type MerchantForm = {
    merchant_id: string
    name: string
    status: MerchantStatus
}

const EMPTY_FORM: MerchantForm = {
    merchant_id: "",
    name: "",
    status: "ACTIVE",
}

function formatDate(value: string): string {
    const date = new Date(value)
    return Number.isNaN(date.getTime())
        ? "—"
        : date.toLocaleDateString(undefined, {
            month: "short",
            day: "numeric",
            year: "numeric",
        })
}

export default function Merchants() {
    const [merchants, setMerchants] = useState<Merchant[]>([])
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)
    const [form, setForm] = useState<MerchantForm>(EMPTY_FORM)
    const [editingId, setEditingId] = useState<string | null>(null)
    const [showForm, setShowForm] = useState(false)
    const [submitting, setSubmitting] = useState(false)
    const [formError, setFormError] = useState<string | null>(null)
    const [success, setSuccess] = useState<string | null>(null)
    const [search, setSearch] = useState("")
    const [statusFilter, setStatusFilter] = useState<"ALL" | MerchantStatus>("ALL")
    const [selectedMerchant, setSelectedMerchant] = useState<Merchant | null>(null)

    const loadMerchants = useCallback(async () => {
        try {
            setLoading(true)
            setError(null)
            setMerchants(await getMerchants())
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to load merchants.")
        } finally {
            setLoading(false)
        }
    }, [])

    useEffect(() => {
        void loadMerchants()
    }, [loadMerchants])

    const openCreate = () => {
        setEditingId(null)
        setForm(EMPTY_FORM)
        setFormError(null)
        setSuccess(null)
        setShowForm(true)
    }

    const openEdit = (merchant: Merchant) => {
        setEditingId(merchant.merchant_id)
        setForm({
            merchant_id: merchant.merchant_id,
            name: merchant.name,
            status: merchant.status,
        })
        setFormError(null)
        setSuccess(null)
        setShowForm(true)
    }

    const closeForm = () => {
        if (submitting) return
        setShowForm(false)
        setEditingId(null)
        setForm(EMPTY_FORM)
        setFormError(null)
    }

    const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
        event.preventDefault()
        setFormError(null)
        setSuccess(null)

        const name = form.name.trim()
        const merchantId = form.merchant_id.trim()
        if (!editingId && !merchantId) {
            setFormError("Merchant ID is required.")
            return
        }
        if (!name) {
            setFormError("Merchant name is required.")
            return
        }

        try {
            setSubmitting(true)
            if (editingId) {
                await updateMerchant(editingId, { name, status: form.status })
                setSuccess("Merchant updated successfully.")
            } else {
                await createMerchant({
                    merchant_id: merchantId,
                    name,
                    status: form.status,
                })
                setSuccess("Merchant created successfully.")
            }
            setShowForm(false)
            setEditingId(null)
            setForm(EMPTY_FORM)
            await loadMerchants()
        } catch (err) {
            setFormError(err instanceof Error ? err.message : "Unable to save merchant.")
        } finally {
            setSubmitting(false)
        }
    }

    const activeCount = merchants.filter((item) => item.status === "ACTIVE").length
    const visibleMerchants = merchants.filter((merchant) => {
        const query = search.trim().toLocaleLowerCase()
        const matchesQuery = !query || merchant.name.toLocaleLowerCase().includes(query) || merchant.merchant_id.toLocaleLowerCase().includes(query)
        return matchesQuery && (statusFilter === "ALL" || merchant.status === statusFilter)
    })

    return (
        <div className="cards-page merchants-page">
            <section className="cards-page-header">
                <div>
                    <h2>Merchant Management</h2>
                    <p>Create, review and update merchant records used by the payment simulation.</p>
                </div>
                <div className="cards-header-actions">
                    <button type="button" className="text-button" onClick={() => void loadMerchants()} disabled={loading}>
                        {loading ? "Refreshing..." : "Refresh →"}
                    </button>
                    <button type="button" className="action-button primary" onClick={openCreate}>
                        + Add Merchant
                    </button>
                </div>
            </section>

            {error && (
                <div className="dashboard-error">
                    <div><strong>Unable to load merchants</strong><p>{error}</p></div>
                    <button type="button" className="action-button" onClick={() => void loadMerchants()}>Retry</button>
                </div>
            )}
            {success && <div className="cards-success-message">{success}</div>}

            <section className="cards-stats-grid">
                <article className="stat-card">
                    <div className="stat-card-top"><div className="stat-icon neutral">▣</div><span className="stat-change neutral">TOTAL</span></div>
                    <div className="stat-value">{loading ? "…" : merchants.length}</div>
                    <div className="stat-label">Total Merchants</div>
                    <div className="stat-description">registered merchant profiles</div>
                </article>
                <article className="stat-card">
                    <div className="stat-card-top"><div className="stat-icon success">✓</div><span className="stat-change success">ACTIVE</span></div>
                    <div className="stat-value">{loading ? "…" : activeCount}</div>
                    <div className="stat-label">Active Merchants</div>
                    <div className="stat-description">available for payment flows</div>
                </article>
                <article className="stat-card">
                    <div className="stat-card-top"><div className="stat-icon neutral">◷</div><span className="stat-change neutral">STATUS</span></div>
                    <div className="stat-value">{loading ? "…" : merchants.length - activeCount}</div>
                    <div className="stat-label">Inactive / Suspended</div>
                    <div className="stat-description">not currently active</div>
                </article>
            </section>

            {selectedMerchant && (
                <section className="panel merchant-detail-panel">
                    <div className="panel-header">
                        <div><h2>Merchant Details</h2><p>Merchant profile and record timestamps.</p></div>
                        <button type="button" className="text-button" onClick={() => setSelectedMerchant(null)}>Close</button>
                    </div>
                    <div className="merchant-detail-grid">
                        <div><span>Merchant name</span><strong>{selectedMerchant.name}</strong></div>
                        <div><span>Merchant ID</span><strong>{selectedMerchant.merchant_id}</strong></div>
                        <div><span>Status</span><strong>{selectedMerchant.status}</strong></div>
                        <div><span>Created</span><strong>{formatDate(selectedMerchant.created_at)}</strong></div>
                        <div><span>Last updated</span><strong>{formatDate(selectedMerchant.updated_at)}</strong></div>
                    </div>
                    <div className="card-detail-actions">
                        <button type="button" className="action-button primary" onClick={() => { openEdit(selectedMerchant); setSelectedMerchant(null) }}>Edit Merchant</button>
                    </div>
                </section>
            )}

            {showForm && (
                <section className="panel merchant-form-panel">
                    <div className="panel-header">
                        <div>
                            <h2>{editingId ? "Edit Merchant" : "Create Merchant"}</h2>
                            <p>{editingId ? "Update the merchant name or operating status." : "Register a merchant for the mock payment environment."}</p>
                        </div>
                    </div>
                    <form className="merchant-form" onSubmit={handleSubmit}>
                        {!editingId && (
                            <div className="form-field">
                                <label htmlFor="merchant-id">Merchant ID</label>
                                <input id="merchant-id" value={form.merchant_id} maxLength={255} onChange={(event) => setForm((current) => ({ ...current, merchant_id: event.target.value }))} placeholder="e.g. merchant-demo-001" disabled={submitting} />
                            </div>
                        )}
                        <div className="form-field">
                            <label htmlFor="merchant-name">Merchant Name</label>
                            <input id="merchant-name" value={form.name} maxLength={255} onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))} placeholder="e.g. Demo Store" disabled={submitting} />
                        </div>
                        <div className="form-field">
                            <label htmlFor="merchant-status">Status</label>
                            <select id="merchant-status" value={form.status} onChange={(event) => setForm((current) => ({ ...current, status: event.target.value as MerchantStatus }))} disabled={submitting}>
                                <option value="ACTIVE">Active</option>
                                <option value="INACTIVE">Inactive</option>
                                <option value="SUSPENDED">Suspended</option>
                            </select>
                        </div>
                        {formError && <div className="card-form-error">{formError}</div>}
                        <div className="card-form-actions">
                            <button type="button" className="action-button" onClick={closeForm} disabled={submitting}>Cancel</button>
                            <button type="submit" className="action-button primary" disabled={submitting}>{submitting ? "Saving..." : editingId ? "Save Changes" : "Create Merchant"}</button>
                        </div>
                    </form>
                </section>
            )}

            <section className="panel merchant-list-panel">
                <div className="panel-header merchant-list-header">
                    <div className="merchant-list-heading"><h2>Registered Merchants</h2><p>Merchant identifiers, operating status and record timestamps.</p></div>
                    <div className="merchant-list-toolbar">
                        <div className="merchant-search-field">
                            <span className="merchant-search-icon" aria-hidden="true">⌕</span>
                            <input aria-label="Search merchants" type="search" placeholder="Search merchants..." value={search} onChange={(event) => setSearch(event.target.value)} />
                            {search && <button type="button" className="merchant-clear-search" aria-label="Clear search" onClick={() => setSearch("")}>×</button>}
                        </div>
                        <label className="merchant-filter-field"><span>Status</span><select aria-label="Filter merchants by status" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as "ALL" | MerchantStatus)}><option value="ALL">All statuses</option><option value="ACTIVE">Active</option><option value="INACTIVE">Inactive</option><option value="SUSPENDED">Suspended</option></select></label>
                        <span className="merchant-count"><strong>{visibleMerchants.length}</strong> of {merchants.length} merchants</span>
                    </div>
                </div>
                {loading ? (
                    <div className="merchant-empty">Loading merchants...</div>
                ) : merchants.length === 0 ? (
                    <div className="merchant-empty">No merchants have been created yet. Add the first merchant to get started.</div>
                ) : visibleMerchants.length === 0 ? (
                    <div className="merchant-empty merchant-filter-empty"><span className="merchant-empty-icon" aria-hidden="true">⌕</span><strong>No matching merchants</strong><p>Try another name or merchant ID, or clear the current filters.</p><button type="button" className="action-button" onClick={() => { setSearch(""); setStatusFilter("ALL") }}>Clear filters</button></div>
                ) : (
                    <div className="merchant-table-wrap">
                        <table className="merchant-table">
                            <thead><tr><th>Merchant</th><th>Merchant ID</th><th>Status</th><th>Created</th><th>Updated</th><th>Action</th></tr></thead>
                            <tbody>
                                {visibleMerchants.map((merchant) => (
                                    <tr key={merchant.merchant_id}>
                                        <td><strong>{merchant.name}</strong></td>
                                        <td><code>{merchant.merchant_id}</code></td>
                                        <td><span className={`merchant-status ${merchant.status.toLowerCase()}`}>{merchant.status}</span></td>
                                        <td>{formatDate(merchant.created_at)}</td>
                                        <td>{formatDate(merchant.updated_at)}</td>
                                        <td><button type="button" className="text-button" onClick={() => setSelectedMerchant(merchant)}>Details</button><button type="button" className="text-button" onClick={() => openEdit(merchant)}>Edit</button></td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </section>
        </div>
    )
}
