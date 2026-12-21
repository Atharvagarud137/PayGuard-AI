import { useCallback, useEffect, useMemo, useState } from "react"\nimport { API_BASE_URL as API } from "../lib/api"

const API = "http://127.0.0.1:8000/api/v1"
type Run = { run_id: string; scenario_id: string; scenario_name: string; scenario_version: number; status: string; created_at: string; replay_of_run_id?: string | null; report_available: boolean }
type Overview = { total_runs: number; status_counts: Record<string, number>; recent_runs: Run[] }
type Detail = { evidence: Record<string, unknown>; timeline: Array<{ sequence: number; event_type: string; occurred_at: string; step_id?: string; assertion_id?: string; payload: Record<string, unknown> }>; report: Record<string, unknown> }

export default function ScenarioRuns() {
    const [overview, setOverview] = useState<Overview | null>(null)
    const [selected, setSelected] = useState<string | null>(null)
    const [detail, setDetail] = useState<Detail | null>(null)
    const [loading, setLoading] = useState(true)
    const [busy, setBusy] = useState(false)
    const [error, setError] = useState<string | null>(null)\n    const [query, setQuery] = useState("")\n    const [statusFilter, setStatusFilter] = useState("all")\n    const [query, setQuery] = useState("")\n    const [statusFilter, setStatusFilter] = useState("all")

    const load = useCallback(async () => {
        setLoading(true); setError(null)
        try {
            const response = await fetch(`${API}/dashboard/scenario-runs`)
            if (!response.ok) throw new Error(`Run history unavailable (HTTP ${response.status})`)
            const data = await response.json() as Overview
            setOverview(data)
            if (selected && !data.recent_runs.some(run => run.run_id === selected)) setSelected(null)
        } catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to load run history") }
        finally { setLoading(false) }
    }, [selected])

    const inspect = useCallback(async (runId: string) => {
        setSelected(runId); setDetail(null); setError(null)
        try {
            const [evidence, timeline, report] = await Promise.all([
                fetch(`${API}/scenario-runs/${encodeURIComponent(runId)}/evidence`),
                fetch(`${API}/scenario-runs/${encodeURIComponent(runId)}/timeline`),
                fetch(`${API}/scenario-runs/${encodeURIComponent(runId)}/report`),
            ])
            if (!evidence.ok) throw new Error(`Evidence unavailable (HTTP ${evidence.status})`)
            if (!timeline.ok) throw new Error(`Timeline unavailable (HTTP ${timeline.status})`)
            if (!report.ok && report.status !== 409) throw new Error(`Report unavailable (HTTP ${report.status})`)
            setDetail({ evidence: await evidence.json(), timeline: await timeline.json(), report: report.ok ? await report.json() : {} })
        } catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to inspect run") }
    }, [])

    useEffect(() => { void load() }, [load])

    async function executeSample() {
        setBusy(true); setError(null)
        try {
            const response = await fetch(`${API}/sample-merchant/scenario-runs`, { method: "POST" })
            if (!response.ok) throw new Error(`Sample scenario failed (HTTP ${response.status})`)
            const result = await response.json() as { run_id: string }
            await load()
            await inspect(result.run_id)
        } catch (cause) { setError(cause instanceof Error ? cause.message : "Sample scenario could not run") }
        finally { setBusy(false) }
    }

    async function replay() {
        if (!selected) return
        setBusy(true); setError(null)
        try {
            const response = await fetch(`${API}/sample-merchant/scenario-runs/${encodeURIComponent(selected)}/replay`, { method: "POST" })
            if (!response.ok) throw new Error(`Replay rejected (HTTP ${response.status})`)
            const result = await response.json() as { run_id: string }
            await load()
            await inspect(result.run_id)
        } catch (cause) { setError(cause instanceof Error ? cause.message : "Replay could not be created") }
        finally { setBusy(false) }
    }

    const filteredRuns = useMemo(() => {
        const term = query.trim().toLowerCase()
        return (overview?.recent_runs ?? []).filter(run => {
            const matchesQuery = !term || [run.scenario_name, run.scenario_id, run.run_id].join(" ").toLowerCase().includes(term)
            const matchesStatus = statusFilter === "all" || run.status === statusFilter
            return matchesQuery && matchesStatus
        })
    }, [overview, query, statusFilter])

    const filteredRuns = useMemo(() => {
        const term = query.trim().toLowerCase()
        return (overview?.recent_runs ?? []).filter(run => {
            const matchesQuery = !term || [run.scenario_name, run.scenario_id, run.run_id].join(" ").toLowerCase().includes(term)
            const matchesStatus = statusFilter === "all" || run.status === statusFilter
            return matchesQuery && matchesStatus
        })
    }, [overview, query, statusFilter])

    const evidence = detail?.evidence as { step_results?: Array<Record<string, unknown>>; assertion_results?: Array<Record<string, unknown>> } | undefined
    return <section className="scenario-runs-page">
        <div className="scenario-library-toolbar">
            <div><h2>Scenario runs</h2><p>Execute the fixed synthetic merchant contract and inspect persisted evidence.</p></div>
            <div className="scenario-run-actions">
                <button type="button" className="action-button" disabled={busy} onClick={() => void executeSample()}>{busy ? "Working…" : "Run sample merchant"}</button>
                <button type="button" className="text-button" disabled={loading || busy} onClick={() => void load()}>Refresh history</button>
            </div>
        </div>
        {error && <p role="alert" className="scenario-library-error">{error}</p>}
        {loading && <p role="status" className="scenario-library-state">Loading run history…</p>}
        {!loading && overview && <div className="scenario-library-layout">
            <div className="scenario-catalog">
                <div className="scenario-run-counts"><strong>{overview.total_runs} total runs</strong>{Object.entries(overview.status_counts).map(([status,count]) => <span key={status}>{status}: {count}</span>)}</div>
                {overview.recent_runs.length === 0 && <p className="scenario-library-state">No runs recorded yet. Run the synthetic merchant scenario to create evidence.</p>}
                <div className="scenario-run-filters">
                    <label>Search runs<input aria-label="Search runs" value={query} onChange={event => setQuery(event.target.value)} placeholder="Scenario, ID or run ID" /></label>
                    <label>Status<select aria-label="Filter runs by status" value={statusFilter} onChange={event => setStatusFilter(event.target.value)}><option value="all">All statuses</option>{Object.keys(overview.status_counts).sort().map(status => <option key={status} value={status}>{status}</option>)}</select></label>
                </div>
                {overview.recent_runs.length > 0 && filteredRuns.length === 0 && <p className="scenario-library-state">No runs match these filters.</p>}
                {filteredRuns.map(run => <article className="scenario-catalog-item" key={run.run_id}>
                    <h3>{run.scenario_name}</h3><code>{run.run_id}</code>
                    <p>{run.scenario_id} · v{run.scenario_version}</p>
                    <p>Status: <strong>{run.status}</strong></p>
                    <button type="button" className="text-button" onClick={() => void inspect(run.run_id)}>Inspect evidence</button>
                </article>)}
            </div>
            <aside className="scenario-detail" aria-live="polite">
                {!selected && <p className="scenario-library-state">Select a run to inspect its evidence and ordered timeline.</p>}
                {selected && !detail && <p role="status" className="scenario-library-state">Loading run evidence…</p>}
                {detail && <>
                    <h3>Run evidence</h3><code>{selected}</code>
                    <div className="scenario-run-actions"><button type="button" className="action-button" disabled={busy} onClick={() => void replay()}>Replay sample run</button></div>
                    <h4>Step results</h4>
                    {(evidence?.step_results ?? []).map((item,index) => <p key={String(item.step_id ?? index)}>{String(item.step_id)} · {String(item.status)}{item.error ? ` · ${String(item.error)}` : ""}</p>)}
                    <h4>Assertion results</h4>
                    {(evidence?.assertion_results ?? []).map((item,index) => <p key={String(item.assertion_id ?? index)}>{String(item.assertion_id)} · {String(item.status)}</p>)}
                    <h4>Ordered timeline</h4>
                    <ol>{detail.timeline.map(event => <li key={event.sequence}><strong>{event.event_type}</strong> · {event.step_id ?? event.assertion_id ?? "run"} <small>{new Date(event.occurred_at).toLocaleString()}</small></li>)}</ol>
                    <h4>Report payload</h4>
                    <pre className="scenario-report-json">{JSON.stringify(detail.report, null, 2)}</pre>
                </>}
            </aside>
        </div>}
    </section>
}
