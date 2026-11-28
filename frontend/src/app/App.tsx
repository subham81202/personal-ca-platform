import { useState } from "react";
import { AppShell, type NavSection } from "../components/AppShell";
import { AccountingWorkspace } from "../features/accounting/AccountingWorkspace";
import { AssistantWorkspace } from "../features/assistant/AssistantWorkspace";
import { DocumentsWorkspace } from "../features/documents/DocumentsWorkspace";
import { ReturnsWorkspace } from "../features/returns/ReturnsWorkspace";
import { TaxEngineWorkspace } from "../features/tax/TaxEngineWorkspace";

export function App() {
  const [section, setSection] = useState<NavSection>("returns");

  return (
    <AppShell activeSection={section} onSelectSection={setSection}>
      {section === "accounting" && <AccountingWorkspace />}
      {section === "documents" && <DocumentsWorkspace />}
      {section === "tax" && <TaxEngineWorkspace openReturns={() => setSection("returns")} />}
      {section === "assistant" && <AssistantWorkspace />}
      {section === "returns" && <ReturnsWorkspace onNavigate={setSection} />}
    </AppShell>
  );
}
