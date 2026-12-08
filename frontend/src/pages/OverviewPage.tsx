import { RefreshCw, AlertCircle, GitBranch, ShieldAlert } from "lucide-react";
import type {
  CanonicalNode,
  GraphSyncReport,
  KnowledgeQualityIssue,
} from "../types/graph";
import { CriticalityBadge } from "../components/ProvenanceBadge";

interface OverviewPageProps {
  nodes: CanonicalNode[];
  issues: KnowledgeQualityIssue[];
  lastSync: GraphSyncReport | null;
  syncing: boolean;
  canSync: boolean;
  onSync: () => void;
  onInspectNode: (nodeId: string) => void;
}

export function OverviewPage({
  nodes,
  issues,
  lastSync,
  syncing,
  canSync,
  onSync,
  onInspectNode,
}: OverviewPageProps) {
  const tier1Count = nodes.filter((n) => n.criticality === "TIER_1").length;
  const datasetCount = nodes.filter((n) => n.asset_type === "Dataset").length;

  return (
    <div className="space-y-6 max-w-6xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-medium text-[#202124]">
            Platform Overview — Olist Data Reliability
          </h1>
          <p className="text-sm text-[#5F6368] mt-0.5">
            L0–L3 knowledge-first control plane backed by BigQuery Knowledge Graph &amp; Dataplex.
          </p>
        </div>

        <button
          type="button"
          disabled={syncing || !canSync}
          onClick={onSync}
          title={canSync ? "Sync Dataplex, Lineage & Governance YAML" : "Viewer role cannot trigger sync"}
          className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium rounded bg-[#1A73E8] text-white hover:bg-[#1557B0] disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <RefreshCw className={`w-4 h-4 ${syncing ? "animate-spin" : ""}`} />
          {syncing ? "Syncing Knowledge Graph..." : "Sync Catalog & Lineage"}
        </button>
      </div>

      {lastSync && (
        <div className="bg-white border border-[#DADCE0] rounded-lg p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="space-y-0.5">
            <div className="font-medium text-[#202124]">
              Latest Sync: <span className="font-mono">{lastSync.graph_version}</span>
            </div>
            <div className="text-[#5F6368]">
              Upserted {lastSync.nodes_upserted} nodes, {lastSync.edges_upserted} edges,{" "}
              {lastSync.quality_issues_recorded} knowledge-quality checks.
            </div>
          </div>
          {lastSync.degraded_sources.length > 0 && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#FEF7E0] text-[#B06000] border border-[#FDE293] font-medium">
              <AlertCircle className="w-3.5 h-3.5" />
              Degraded Sources: {lastSync.degraded_sources.join(", ")}
            </span>
          )}
        </div>
      )}

      {/* Summary Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-[#DADCE0] rounded-lg p-4">
          <div className="text-xs text-[#5F6368]">Canonical Graph Assets</div>
          <div className="text-2xl font-medium text-[#202124] mt-1">{nodes.length}</div>
        </div>
        <div className="bg-white border border-[#DADCE0] rounded-lg p-4">
          <div className="text-xs text-[#5F6368]">BigQuery Datasets</div>
          <div className="text-2xl font-medium text-[#202124] mt-1">{datasetCount}</div>
        </div>
        <div className="bg-white border border-[#DADCE0] rounded-lg p-4">
          <div className="text-xs text-[#5F6368]">Tier-1 Critical Assets</div>
          <div className="text-2xl font-medium text-[#C5221F] mt-1">{tier1Count}</div>
        </div>
        <div className="bg-white border border-[#DADCE0] rounded-lg p-4">
          <div className="text-xs text-[#5F6368]">Knowledge Quality Defects</div>
          <div className="text-2xl font-medium text-[#B06000] mt-1">{issues.length}</div>
        </div>
      </div>

      {/* Canonical Asset Inventory */}
      <div className="bg-white border border-[#DADCE0] rounded-lg overflow-hidden">
        <div className="px-4 py-3 border-b border-[#DADCE0] flex items-center justify-between">
          <h2 className="text-sm font-medium text-[#202124]">
            Canonical Assets ({nodes.length})
          </h2>
          <span className="text-xs text-[#5F6368]">Click any asset to inspect lineage &amp; blast radius</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F8F9FA] text-[#5F6368] border-b border-[#DADCE0]">
              <tr>
                <th className="px-4 py-2.5 font-medium">Display Name</th>
                <th className="px-4 py-2.5 font-medium">Type</th>
                <th className="px-4 py-2.5 font-medium">Owner</th>
                <th className="px-4 py-2.5 font-medium">Criticality</th>
                <th className="px-4 py-2.5 font-medium">Source</th>
                <th className="px-4 py-2.5 font-medium text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DADCE0]">
              {nodes.map((node) => (
                <tr key={node.node_id} className="hover:bg-[#F8F9FA]">
                  <td className="px-4 py-2.5">
                    <div className="font-medium text-[#202124]">{node.display_name}</div>
                    <div className="font-mono text-[11px] text-[#5F6368]">{node.node_id}</div>
                  </td>
                  <td className="px-4 py-2.5">{node.asset_type}</td>
                  <td className="px-4 py-2.5">
                    {node.owner || (
                      <span className="text-[#B06000] font-medium">Unavailable</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5">
                    <CriticalityBadge criticality={node.criticality} />
                  </td>
                  <td className="px-4 py-2.5 text-[#5F6368]">{node.source_system}</td>
                  <td className="px-4 py-2.5 text-right">
                    <button
                      type="button"
                      onClick={() => onInspectNode(node.node_id)}
                      className="inline-flex items-center gap-1 text-[#1A73E8] hover:underline font-medium"
                    >
                      <GitBranch className="w-3.5 h-3.5" />
                      Traverse
                    </button>
                  </td>
                </tr>
              ))}
              {nodes.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-[#5F6368]">
                    No graph nodes persisted yet. Click &ldquo;Sync Catalog &amp; Lineage&rdquo; to populate.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {issues.length > 0 && (
        <div className="bg-white border border-[#DADCE0] rounded-lg overflow-hidden">
          <div className="px-4 py-3 border-b border-[#DADCE0] flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-[#B06000]" />
            <h2 className="text-sm font-medium text-[#202124]">
              Knowledge Quality Defects ({issues.length})
            </h2>
          </div>
          <div className="divide-y divide-[#DADCE0] text-xs">
            {issues.slice(0, 10).map((issue) => (
              <div key={issue.issue_id} className="px-4 py-2.5 flex items-center justify-between gap-4">
                <div>
                  <span className="font-mono font-medium text-[#B06000] mr-2">
                    [{issue.issue_type}]
                  </span>
                  <span>{issue.description}</span>
                </div>
                <span className="text-[#5F6368] font-mono shrink-0">{issue.severity}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
