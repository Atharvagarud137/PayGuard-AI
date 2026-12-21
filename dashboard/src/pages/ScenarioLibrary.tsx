import { useEffect, useMemo, useState } from "react"

type Scenario = { scenario_id: string; name: string; description?: string | null; tags: string[]; versions: number[] }
type Definition = { scenario_id: string; name: string; version: number; description?: string | null; tags: string[]; steps: Array<{ step_id: string; action: string; description?: string | null }>; assertions: Array<{ assertion_id: string; kind: string; expected: unknown }> }
import { API_BASE_URL as API } from "../lib/api"

export default function ScenarioLibrary() {
    const [items, setItems] = useState<Scenario[]>([])
    const [selected, setSelected] = useState<Definition | null>(null)
    const [version, setVersion] = useState("")
    const [query, setQuery] = useState("")
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)

    async function load() {
        setLoading(true); setError(null)
        try {
            const response = await fetch(`${API}/scenarios`)
            if (!response.ok) throw new Error(`Scenario library unavailable (HTTP ${response.status})`)
            setItems(await response.json() as Scenario[])
        } catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to load scenarios") }
        finally { setLoading(false) }
    }
    async function inspect(id: string, selectedVersion: number) {
        setSelected(null); setVersion(String(selectedVersion)); setError(null)
        try {
            const response = await fetch(`${API}/scenarios/${encodeURIComponent(id)}/versions`)
            if (!response.ok) throw new Error(`Scenario versions unavailable (HTTP ${response.status})`)
            const versions = await response.json() as Definition[]
            const definition = versions.find(item => item.version === selectedVersion)
            if (!definition) throw new Error("Requested immutable version was not returned")
            setSelected(definition)
        } catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to inspect scenario") }
    }
    useEffect(() => { void load() }, [])
    const filtered = useMemo(() => {
        const term = query.trim().toLowerCase()
        return items.filter(item => !term || [item.name, item.scenario_id, item.description ?? "", ...item.tags].join(" ").toLowerCase().includes(term))
    }, [items, query])

    return <section className="scenario-library" aria-labelledby="scenario-library-title">
        <div className="scenario-library-toolbar">
            <div><h2 id="scenario-library-title">Scenario library</h2><p>Browse saved definitions and inspect immutable versions.</p></div>
            <button type="button" className="action-button" onClick={() => void load()}>Refresh</button>
        </div>
        <label className="scenario-search">Search scenarios
            <input value={query} onChange={event => setQuery(event.target.value)} placeholder="Name, ID or tag" />
        </label>
        {loading && <p role="status" className="scenario-library-state">Loading scenarios…</p>}
        {!loading && error && <div role="alert" className="scenario-library-state scenario-library-error">{error} <button type="button" onClick={() => void load()}>Retry</button></div>}
        {!loading && !error && filtered.length === 0 && <p className="scenario-library-state">{items.length ? "No scenarios match this search." : "No saved scenarios yet."}</p>}
        {!loading && !error && <div className="scenario-library-layout">
            <div className="scenario-catalog" aria-label="Saved scenarios">
                {filtered.map(item => <article key={item.scenario_id} className="scenario-catalog-item">
                    <h3>{item.name}</h3><code>{item.scenario_id}</code>
                    <p>{item.description || "No description supplied."}</p>
                    <div className="scenario-tags">{item.tags.map(tag => <span key={tag}>{tag}</span>)}</div>
                    <label>Version
                        <select aria-label={`Version for ${item.name}`} value={version && selected?.scenario_id === item.scenario_id ? version : String(Math.max(...item.versions))} onChange={event => void inspect(item.scenario_id, Number(event.target.value))}>
                            {[...item.versions].sort((a,b) => b-a).map(v => <option key={v} value={v}>v{v}</option>)}
                        </select>
                    </label>
                    <button type="button" className="text-button" onClick={() => void inspect(item.scenario_id, Math.max(...item.versions))}>Inspect latest version</button>
                </article>)}
            </div>
            <aside className="scenario-detail" aria-live="polite">
                {selected ? <>
                    <h3>{selected.name}</h3><p><code>{selected.scenario_id}</code> · immutable v{selected.version}</p>
                    <p>{selected.description || "No description supplied."}</p>
                    <h4>Steps ({selected.steps.length})</h4>
                    <ol>{selected.steps.map(step => <li key={step.step_id}><strong>{step.step_id}</strong> · {step.action}<p>{step.description}</p></li>)}</ol>
                    <h4>Assertions ({selected.assertions.length})</h4>
                    <ul>{selected.assertions.map(assertion => <li key={assertion.assertion_id}><strong>{assertion.assertion_id}</strong> · {assertion.kind}</li>)}</ul>
                </> : <p className="scenario-library-state">Select a scenario version to inspect its definition.</p>}
            </aside>
        </div>}
    </section>
}
