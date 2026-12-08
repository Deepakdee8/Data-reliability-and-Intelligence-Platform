import { useCallback, useEffect, useState } from "react";
import { connectedOpsApi } from "./api/client";
import { AppShell, type NavSection } from "./components/AppShell";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ComingSoonPage } from "./pages/ComingSoonPage";
import { LineagePage } from "./pages/LineagePage";
import { OverviewPage } from "./pages/OverviewPage";
import type {
  CanonicalNode,
  GraphSyncReport,
  HealthStatus,
  KnowledgeQualityIssue,
} from "./types/graph";

function ConsoleContent() {
  const { auth } = useAuth();
  const [section, setSection] = useState<NavSection>("lineage");
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [nodes, setNodes] = useState<CanonicalNode[]>([]);
  const [issues, setIssues] = useState<KnowledgeQualityIssue[]>([]);
  const [lastSync, setLastSync] = useState<GraphSyncReport | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [selectedNodeId, setSelectedNodeId] = useState<string>(
    "dataset://bq/olist_products/customer360"
  );

  const loadGraphData = useCallback(async () => {
    try {
      const [h, n, q] = await Promise.all([
        connectedOpsApi.getHealth(auth),
        connectedOpsApi.listNodes(auth),
        connectedOpsApi.listQualityIssues(auth),
      ]);
      setHealth(h);
      setNodes(n);
      setIssues(q);
      if (n.length > 0 && !n.some((item) => item.node_id === selectedNodeId)) {
        const preferred =
          n.find((item) => item.node_id.includes("customer360")) ?? n[0];
        setSelectedNodeId(preferred.node_id);
      }
    } catch {
      // Backend might still be starting up
    }
  }, [auth, selectedNodeId]);

  useEffect(() => {
    void loadGraphData();
  }, [loadGraphData]);

  const handleSync = async () => {
    setSyncing(true);
    try {
      const report = await connectedOpsApi.syncGraph(auth);
      setLastSync(report);
      await loadGraphData();
    } finally {
      setSyncing(false);
    }
  };

  const canSync =
    auth.role === "DataOpsEngineer" || auth.role === "OperationsLead";

  return (
    <AppShell activeSection={section} onNavigate={setSection} health={health}>
      {section === "overview" && (
        <OverviewPage
          nodes={nodes}
          issues={issues}
          lastSync={lastSync}
          syncing={syncing}
          canSync={canSync}
          onSync={() => void handleSync()}
          onInspectNode={(id) => {
            setSelectedNodeId(id);
            setSection("lineage");
          }}
        />
      )}
      {section === "lineage" && (
        <LineagePage
          nodes={nodes}
          selectedNodeId={selectedNodeId}
          onChangeNodeId={setSelectedNodeId}
        />
      )}
      {section === "investigations" && (
        <ComingSoonPage
          storyId="DO-01"
          title="Intelligent Pipeline Failure Investigation"
          phase="Scheduled for Phase 2"
          summary="Correlates failed/delayed Olist pipeline runs, logs, alerts, DQ outcomes, and recent changes into a fact-vs-hypothesis timeline using Google ADK (gemini-2.5-pro)."
        />
      )}
      {section === "dq" && (
        <ComingSoonPage
          storyId="DO-02"
          title="Data Quality Impact Intelligence"
          phase="Scheduled for Phase 3"
          summary="Links BigQuery DQ rule violations to downstream Data Products and Tier-1 Business Services via deterministic DO-03 traversal."
        />
      )}
      {section === "recovery" && (
        <ComingSoonPage
          storyId="DO-04"
          title="Evidence-Based Recovery Recommendation & L3 Approvals"
          phase="Scheduled for Phase 4"
          summary="Ranks policy-checked recovery options with versioned runbooks, immutable Decision Records, explicit human approval, and mandatory post-action verification."
        />
      )}
      {section === "sla" && (
        <ComingSoonPage
          storyId="DO-05"
          title="Proactive Data Freshness & SLA Risk"
          phase="Scheduled for Phase 5"
          summary="Computes explainable P50/P95 runtime projections over historical BigQuery executions and downstream critical paths."
        />
      )}
      {section === "changes" && (
        <ComingSoonPage
          storyId="DO-06"
          title="Data Change Impact & Release Risk Gate"
          phase="Scheduled for Phase 6"
          summary="Evaluates proposed BigQuery schema and pipeline changes deterministically (Proceed / Proceed with Controls / Hold / Block) with post-deployment verification."
        />
      )}
    </AppShell>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <ConsoleContent />
    </AuthProvider>
  );
}
