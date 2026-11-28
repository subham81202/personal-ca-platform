import { useState, type CSSProperties, type ReactNode } from "react";
import { Icon } from "./Icon";

export type NavSection = "returns" | "tax" | "accounting" | "documents" | "assistant";
const items: { id: NavSection; label: string }[] = [
  { id: "returns", label: "Returns & deadlines" },
  { id: "tax", label: "Tax calculator" },
  { id: "accounting", label: "Cash flow" },
  { id: "documents", label: "Documents" },
  { id: "assistant", label: "Tax assistant" },
];
interface Props {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  children: ReactNode;
}
export function AppShell({ activeSection, onSelectSection, children }: Props) {
  const [menuOpen, setMenuOpen] = useState(false);
  const label = items.find(item => item.id === activeSection)?.label;
  return (
    <div className="app-shell">
      <a className="skip" href="#content">Skip to workspace</a>
      <aside className="sidebar">
        <a href="../" className="brand" aria-label="Personal CA home" style={{ color: "inherit", textDecoration: "none" }}><span className="brand-mark" aria-hidden="true"><i/><i/><i/></span>Personal CA</a>
        <button className="menu-toggle" aria-expanded={menuOpen} aria-controls="workspace-nav" onClick={() => setMenuOpen(!menuOpen)}><Icon name="menu"/> Menu</button>
        <nav id="workspace-nav" aria-label="Workspace" className={menuOpen ? "nav-list open" : "nav-list"}>
          <span aria-hidden="true" className="nav-marker" style={{ "--nav-index": items.findIndex(item => item.id === activeSection) } as CSSProperties}/>
          {items.map(({ id, label }) => <button key={id} type="button" className="nav-btn" aria-current={activeSection === id ? "page" : undefined} onClick={() => {
            setMenuOpen(false);
            onSelectSection(id);
            window.scrollTo(0, 0);
            document.getElementById("content")?.focus({ preventScroll: true });
          }}><Icon name={id}/>{label}</button>)}
        </nav>
        <div className="sidebar-notice"><Icon name="shield"/><strong>Assisted preparation</strong><p>Personal CA is not a licensed chartered accountant. Live e-filing is disabled.</p></div>
      </aside>
      <div className="workspace">
        <div className="topbar"><span><Icon name="grid"/> Workspace <b>/</b> <strong>{label}</strong></span><span className="year"><Icon name="calendar"/> TY 2026–27</span></div>
        <main className="main-content" id="content" tabIndex={-1}><div key={activeSection}>{children}</div></main>
      </div>
    </div>
  );
}
