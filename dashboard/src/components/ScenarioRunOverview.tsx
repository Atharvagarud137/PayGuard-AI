import { useCallback, useEffect, useState } from "react"
import "./ScenarioRunOverview.css"

type ScenarioRun = {
    run_id: string; scenario_id: string; scenario_name: string; scenario_version: number
    status: string; created_at: string; failure_classification: string
    failed_steps: number; failed_assertions: number; report_available: boolean
}
type Overview = { total_runs: number; status_counts: Record<string, number>; recent_runs: ScenarioRun[]; recent_limit: number }
const API_BASE_URL = "http://127.0.0.1:8000/api/v1"
const label = (value: string) => value.replaceAll("_", " ")

export default function ScenarioRunOverview() {
    const [overview, setOverview] = useState<Overview | null>(null)
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)
    const load = useCallback(async () => {
        setLoading(true); setError(null)
        try {
            const response = await fetch(`${API_BASE_URL}/dashboard/scenario-runs`)
            if (!response.ok) throw new Error(`Scenario overview unavailable (HTTP ${response.status})`)
            setOverview(await response.json() as Overview)
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : "Scenario overview unavailable")
        } finally { setLoading(false) }
    }, [])
    useEffect(() => { void load() }, [load])
    return (
        <section className="scenario-overview panel" data-testid="scenario-run-overview">
            <div className="panel-header">
                <div><h2>Scenario runs</h2><p>Recent deterministic reliability checks and persisted evidence.</p></div>
                <button type="button" className="text-button" onClick={() => void load()}>Refresh →</button>
            </div>
            {loading && <p className="scenario-overview-state" role="status">Loading scenario runs…</p>}
            {!loading && error && <div className="scenario-overview-state scenario-overview-error" role="alert"><span>{error}</span><button type="button" className="text-button" onClick={() => void load()}>Retry</button></div>}
            {!loading && !error && overview && <>
                <div className="scenario-run-counts">
                    <div><strong>{overview.total_runs}</strong><span>Total runs</span></div>
                    {["passed", "failed", "running", "pending", "cancelled"].map(status => <div key={status}><strong>{overview.status_counts[status] ?? 0}</strong><span>{label(status)}</span></div>)}
                </div>
                {overview.recent_runs.length === 0 ? <p className="scenario-overview-state">No scenario runs yet. Run a saved scenario to see its evidence here.</p> :
                    <div className="scenario-run-list">{overview.recent_runs.map(run => <article className="scenario-run-row" key={run.run_id}>
                        <div className="scenario-run-main"><strong>{run.scenario_name}</strong><span>{run.scenario_id} · v{run.scenario_version} · {new Date(run.created_at).toLocaleString()}</span></div>
                        <div className="scenario-run-meta">
                            <span className={`scenario-run-status status-${run.status}`}>{label(run.status)}</span>
                            {run.failure_classification !== "none" && <span className="scenario-run-classification">{label(run.failure_classification)}</span>}
                            <span>{run.failed_steps} failed steps · {run.failed_assertions} failed assertions</span>
                            {run.report_available && <span className="scenario-run-report-ready">Report ready</span>}
                        </div>
                    </article>)}</div>}
            </>}
        </section>
    )
}
