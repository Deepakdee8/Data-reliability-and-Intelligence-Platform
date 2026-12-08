import { useEffect, useState } from "react";
import { AlertTriangle, ArrowDownRight, ArrowUpRight, Search } from "lucide-react";
import { connectedOpsApi } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { LineageCanvas } from "../components/LineageCanvas";
import { CriticalityBadge, ProvenanceBadge } from "../components/ProvenanceBadge";
import type {
  CanonicalNode,
  RelationshipType,
  TraversalDirection,
  TraversalResult,
} from "../types/graph";

const ALL_RELS: RelationshipType[] = [
  "feeds",
  "composed_of",
  "supports",
  "uses",
  "executes_as",
  "runs_on",
  "contains",
  "owned_by",
];

interface LineagePageProps {
  nodes: CanonicalNode[];
  selectedNodeId: string;
  onChangeNodeId: (id: string) => void;
}

export function LineagePage({
  nodes,
  selectedNodeId,
  onChangeNodeId,
}: LineagePageProps) {
  const { auth } = useAuth();
  const [direction, setDirection] = useState<TraversalDirection>("DOWNSTREAM");
  const [maxDepth, setMaxDepth] = useState<number>(4);
  const [selectedRels, setSelectedRels] = useState<RelationshipType[]>([
    "feeds",
    "composed_of",
    "supports",
    "uses",
  ]);
  const [result, setResult] = useState<TraversalResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [inspectedEntityId, setInspectedEntityId] = useState<string | null>(null);

  const runTraversal = async (targetId = selectedNodeId) => {
    if (!targetId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await connectedOpsApi.traverseGraph(auth, {
        nodeId: targetId,
        direction,
        maxDepth,
        relationships: selectedRels,
      });
      setResult(data);
      setInspectedEntityId(data.entities[0]?.node.node_id ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to traverse graph.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedNodeId && nodes.length > 0) {
      void runTraversal(selectedNodeId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedNodeId, direction, maxDepth, selectedRels, nodes.length]);

  const toggleRel = (rel: RelationshipType) => {
    setSelectedRels((prev) =>
      prev.includes(rel)
        ? prev.length > 1
          ? prev.filter((r) => r !== rel)
          : prev
        : [...prev, rel]
    );
  };

  const inspectedEntity = result?.entities.find(
    (e) => e.node.node_id === inspectedEntityId
  );

  return (
    <div className="space-y-5 max-w-7xl">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-medium text-[#202124]">
              DO-03 · Data Lineage &amp; Blast Radius Intelligence
            </h1>
            <ProvenanceBadge kind="DETERMINISTIC_CALC" />
          </div>
          <p className="text-sm text-[#5F6368] mt-0.5">
            Bounded, cycle-safe BigQuery Knowledge Graph traversal with full hop-level evidence.
          </p>
        </div>
      </div>

      {/* Query Control Panel */}
      <div className="bg-white border border-[#DADCE0] rounded-lg p-4 space-y-3">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-6">
            <label className="block text-xs font-medium text-[#5F6368] mb-1">
              Canonical Root Asset
            </label>
            <select
              value={selectedNodeId}
              onChange={(e) => onChangeNodeId(e.target.value)}
              className="w-full bg-white border border-[#DADCE0] rounded px-3 py-1.5 text-sm text-[#202124] focus:outline-none focus:border-[#1A73E8]"
            >
              {nodes.map((n) => (
                <option key={n.node_id} value={n.node_id}>
                  [{n.asset_type}] {n.display_name} ({n.node_id})
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-3">
            <label className="block text-xs font-medium text-[#5F6368] mb-1">
              Direction
            </label>
            <div className="flex rounded border border-[#DADCE0] overflow-hidden">
              <button
                type="button"
                onClick={() => setDirection("UPSTREAM")}
                className={`flex-1 py-1.5 text-xs font-medium inline-flex items-center justify-center gap-1 ${
                  direction === "UPSTREAM"
                    ? "bg-[#E8F0FE] text-[#1A73E8]"
                    : "bg-white text-[#5F6368]"
                }`}
              >
                <ArrowUpRight className="w-3.5 h-3.5" />
                Upstream
              </button>
              <button
                type="button"
                onClick={() => setDirection("DOWNSTREAM")}
                className={`flex-1 py-1.5 text-xs font-medium inline-flex items-center justify-center gap-1 border-l border-[#DADCE0] ${
                  direction === "DOWNSTREAM"
                    ? "bg-[#E8F0FE] text-[#1A73E8]"
                    : "bg-white text-[#5F6368]"
                }`}
              >
                <ArrowDownRight className="w-3.5 h-3.5" />
                Downstream
              </button>
            </div>
          </div>

          <div className="md:col-span-1">
            <label className="block text-xs font-medium text-[#5F6368] mb-1">
              Depth
            </label>
            <input
              type="number"
              min={1}
              max={8}
              value={maxDepth}
              onChange={(e) =>
                setMaxDepth(Math.min(8, Math.max(1, Number(e.target.value) || 1)))
              }
              className="w-full bg-white border border-[#DADCE0] rounded px-2.5 py-1.5 text-sm"
            />
          </div>

          <div className="md:col-span-2">
            <button
              type="button"
              disabled={loading}
              onClick={() => void runTraversal(selectedNodeId)}
              className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-1.5 text-sm font-medium rounded bg-[#1A73E8] text-white hover:bg-[#1557B0] disabled:opacity-50"
            >
              <Search className="w-4 h-4" />
              {loading ? "Traversing..." : "Traverse"}
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 pt-1">
          <span className="text-xs text-[#5F6368] mr-1">Relationship filters:</span>
          {ALL_RELS.map((rel) => {
            const active = selectedRels.includes(rel);
            return (
              <button
                key={rel}
                type="button"
                onClick={() => toggleRel(rel)}
                className={`px-2 py-0.5 text-[11px] font-mono rounded border transition-colors ${
                  active
                    ? "bg-[#E8F0FE] text-[#1A73E8] border-[#AECBFA]"
                    : "bg-white text-[#5F6368] border-[#DADCE0]"
                }`}
              >
                {rel}
              </button>
            );
          })}
        </div>
      </div>

      {error && (
        <div className="bg-[#FCE8E6] border border-[#F6AEA9] text-[#C5221F] rounded-lg px-4 py-3 text-sm flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Graph Canvas + Path Evidence Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-8 space-y-3">
          <LineageCanvas
            traversal={result}
            onSelectNode={(id) => setInspectedEntityId(id)}
          />
          {result && (
            <div className="bg-white border border-[#DADCE0] rounded-lg px-4 py-2.5 flex flex-wrap gap-4 text-xs text-[#5F6368]">
              <span>
                Graph Version:{" "}
                <strong className="font-mono text-[#202124]">
                  {result.metadata.graph_version}
                </strong>
              </span>
              <span>
                Unique Entities:{" "}
                <strong className="text-[#202124]">
                  {result.metadata.total_unique_entities}
                </strong>
              </span>
              <span>
                Evidence Paths:{" "}
                <strong className="text-[#202124]">
                  {result.metadata.total_paths_returned}
                </strong>
              </span>
              <span>
                BQ Bytes Billed:{" "}
                <strong className="text-[#202124]">
                  {(result.metadata.bytes_billed / (1024 * 1024)).toFixed(2)} MiB
                </strong>
              </span>
            </div>
          )}
        </div>

        <div className="lg:col-span-4 bg-white border border-[#DADCE0] rounded-lg p-4 space-y-3 max-h-[590px] overflow-auto">
          <h2 className="text-sm font-medium text-[#202124] border-b border-[#DADCE0] pb-2">
            Traversed Entities &amp; Evidence Paths
          </h2>

          {result?.entities.map((entity) => {
            const active = entity.node.node_id === inspectedEntity?.node.node_id;
            return (
              <div
                key={entity.node.node_id}
                onClick={() => setInspectedEntityId(entity.node.node_id)}
                className={`p-3 rounded-lg border cursor-pointer space-y-2 ${
                  active
                    ? "border-[#1A73E8] bg-[#E8F0FE]/40"
                    : "border-[#DADCE0] hover:bg-[#F8F9FA]"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-semibold text-[#202124]">
                      {entity.node.display_name}
                    </div>
                    <div className="text-[11px] font-mono text-[#5F6368]">
                      {entity.node.asset_type} · min depth {entity.min_depth}
                    </div>
                  </div>
                  <CriticalityBadge criticality={entity.node.criticality} />
                </div>

                <div className="text-[11px] text-[#5F6368]">
                  Owner:{" "}
                  {entity.owner_available ? (
                    <span className="text-[#202124] font-medium">
                      {entity.node.owner}
                    </span>
                  ) : (
                    <span className="text-[#B06000] font-medium">Unavailable</span>
                  )}
                </div>

                <div className="space-y-1.5 pt-1 border-t border-[#DADCE0]">
                  {entity.paths.map((p, idx) => (
                    <div
                      key={idx}
                      className="text-[11px] bg-[#F8F9FA] rounded p-2 border border-[#DADCE0] space-y-1"
                    >
                      <div className="font-medium text-[#3C4043]">
                        Path #{idx + 1} ({p.depth} hop{p.depth > 1 ? "s" : ""})
                      </div>
                      {p.hops.map((hop) => (
                        <div key={hop.edge_id} className="font-mono text-[10px] text-[#5F6368]">
                          {hop.src_node_id} --[{hop.relationship_type}]--&gt;{" "}
                          {hop.dst_node_id}{" "}
                          <span className="text-[#1967D2]">({hop.source_system})</span>
                        </div>
                      ))}
                    </div>
                  ))}
                </div>
              </div>
            );
          })}

          {result && result.entities.length === 0 && (
            <div className="text-xs text-[#5F6368] py-4">
              No {direction.toLowerCase()} dependencies found within depth {maxDepth}.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
