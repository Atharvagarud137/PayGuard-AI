interface SidebarProps {
    activePage: string
    onNavigate: (page: string) => void
}

const navigationItems = [
    { id: "overview", label: "Overview", icon: "⌂" },
    { id: "transactions", label: "Transactions", icon: "⇄" },
    { id: "cards", label: "Cards", icon: "▣" },
    { id: "merchants", label: "Merchants", icon: "⌘" },
    { id: "schemes", label: "Payment Schemes", icon: "◎" },
    { id: "scenarios", label: "Scenarios", icon: "▤" },
    { id: "scenario-runs", label: "Scenario Runs", icon: "▶" },
    { id: "ai-insights", label: "AI Insights", icon: "✦" },
]

export default function Sidebar({ activePage, onNavigate }: SidebarProps) {
    return (
        <aside className="sidebar">
            <div className="sidebar-brand">
                <div className="brand-mark">P</div>
                <div>
                    <div className="brand-name">PayGuard</div>
                    <div className="brand-subtitle">AI PAYMENT CONTROL</div>
                </div>
            </div>

            <nav className="sidebar-navigation" aria-label="Workspace navigation">
                <div className="navigation-label">WORKSPACE</div>
                {navigationItems.map((item) => (
                    <button
                        key={item.id}
                        type="button"
                        className={`navigation-item ${activePage === item.id ? "active" : ""}`}
                        aria-current={activePage === item.id ? "page" : undefined}
                        onClick={() => onNavigate(item.id)}
                    >
                        <span className="navigation-icon" aria-hidden="true">{item.icon}</span>
                        <span>{item.label}</span>
                    </button>
                ))}
            </nav>

            <div className="sidebar-bottom">
                <div className="environment-card">
                    <div className="environment-status">
                        <span className="status-dot online" />
                        <span>Synthetic demo</span>
                    </div>
                    <div className="environment-url">API: same-origin proxy</div>
                </div>
                <div className="sidebar-footer">
                    <span>PayGuard AI</span>
                    <span>v1.0.0</span>
                </div>
            </div>
        </aside>
    )
}