interface HeaderProps {
    activePage: string
}

const pageTitles: Record<string, string> = {
    overview: "Overview",
    transactions: "Transactions",
    cards: "Cards",
    scenarios: "Scenarios",
    "scenario-runs": "Scenario Runs",
    "ai-insights": "AI Insights",
}

const pageDescriptions: Record<string, string> = {
    overview: "Inspect the synthetic payment simulator and scenario evidence.",
    transactions: "Inspect payment lifecycle events and transaction states.",
    cards: "Manage mock cards and available balances.",
    scenarios: "Browse saved scenario definitions and immutable versions.",
    "scenario-runs": "Execute the synthetic merchant scenario and inspect run evidence.",
    "ai-insights": "AI-assisted analysis is planned and not currently implemented.",
}

export default function Header({ activePage }: HeaderProps) {
    const title = pageTitles[activePage] ?? "Overview"
    const description =
        pageDescriptions[activePage] ??
        "Monitor payment activity and gateway health."

    return (
        <header className="top-header">
            <div className="header-copy">
                <div className="breadcrumb">
                    PayGuard AI <span>/</span> {title}
                </div>

                <h1>{title}</h1>
                <p>{description}</p>
            </div>

            <div className="header-actions">
                <div className="gateway-health">
                    <span className="status-dot online" />
                    <div>
                        <span className="health-label">Environment</span>
                        <span className="health-value">Synthetic demo</span>
                    </div>
                </div>

                <div className="header-divider" />

                <button
                    type="button"
                    className="icon-button"
                    aria-label="Notifications"
                >
                    ♢
                </button>

                <div className="user-avatar">
                    AG
                </div>
            </div>
        </header>
    )
}