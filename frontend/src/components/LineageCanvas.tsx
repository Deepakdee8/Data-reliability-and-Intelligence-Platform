import { useMemo } from "react";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import type { AssetType, CanonicalNode, TraversalResult } from "../types/graph";

interface AssetNodeData extends Record<string, unknown> {
  canonical: CanonicalNode;
  isRoot: boolean;
  hopDepth: number;
  ownerAvailable: boolean;
}

const ASSET_HEADER_COLORS: Record<AssetType, string> = {
  BusinessService: "bg-[#FCE8E6] text-[#C5221F]",
  Application: "bg-[#E8F0FE] text-[#1967D2]",
  DataProduct: "bg-[#E6F4EA] text-[#137333]",
  Dataset: "bg-[#FEF7E0] text-[#B06000]",
  Pipeline: "bg-[#F3E8FD] text-[#7627BB]",
  Workload: "bg-[#F1F3F4] text-[#3C4043]",
  Platform: "bg-[#E8EAED] text-[#3C4043]",
  CloudResource: "bg-[#E4F7FB] text-[#007B83]",
};

function AssetNodeCard({ data }: NodeProps<Node<AssetNodeData>>) {
  const { canonical, isRoot, hopDepth, ownerAvailable } = data;
  const headerCls = ASSET_HEADER_COLORS[canonical.asset_type];

  return (
    <div
      className={`w-64 rounded-lg bg-white shadow-sm border transition-shadow ${
        isRoot
          ? "border-[#1A73E8] ring-2 ring-[#1A73E8]/20"
          : "border-[#DADCE0] hover:border-[#1A73E8]"
      }`}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="!w-2 !h-2 !bg-[#1A73E8] !border-white"
      />
      <div className="px-3 py-1.5 border-b border-[#DADCE0] flex items-center justify-between gap-2">
        <span className={`px-1.5 py-0.5 text-[10px] font-semibold rounded ${headerCls}`}>
          {canonical.asset_type}
        </span>
        <span className="text-[10px] text-[#5F6368] font-mono">
          {isRoot ? "ROOT" : `hop ${hopDepth}`}
        </span>
      </div>
      <div className="px-3 py-2 space-y-1">
        <div className="text-xs font-semibold text-[#202124] truncate" title={canonical.display_name}>
          {canonical.display_name}
        </div>
        <div className="text-[10px] text-[#5F6368] font-mono truncate" title={canonical.node_id}>
          {canonical.node_id}
        </div>
        <div className="pt-1 flex items-center justify-between text-[10px]">
          <span
            className={
              ownerAvailable ? "text-[#3C4043]" : "text-[#B06000] font-medium"
            }
          >
            {ownerAvailable ? canonical.owner : "Owner Unavailable"}
          </span>
          <span className="font-medium text-[#5F6368]">
            {canonical.criticality}
          </span>
        </div>
      </div>
      <Handle
        type="source"
        position={Position.Right}
        className="!w-2 !h-2 !bg-[#1A73E8] !border-white"
      />
    </div>
  );
}

const nodeTypes = { assetNode: AssetNodeCard };

interface LineageCanvasProps {
  traversal: TraversalResult | null;
  onSelectNode: (nodeId: string) => void;
}

export function LineageCanvas({ traversal, onSelectNode }: LineageCanvasProps) {
  const { nodes, edges } = useMemo(() => {
    if (!traversal || !traversal.root_node) {
      return { nodes: [] as Node<AssetNodeData>[], edges: [] as Edge[] };
    }

    const isUpstream = traversal.metadata.direction === "UPSTREAM";
    const nodeMap = new Map<string, { node: CanonicalNode; depth: number; ownerAvail: boolean }>();
    nodeMap.set(traversal.root_node.node_id, {
      node: traversal.root_node,
      depth: 0,
      ownerAvail: Boolean(traversal.root_node.owner),
    });

    const edgeSet = new Map<string, Edge>();

    for (const ent of traversal.entities) {
      nodeMap.set(ent.node.node_id, {
        node: ent.node,
        depth: ent.min_depth,
        ownerAvail: ent.owner_available,
      });

      for (const path of ent.paths) {
        for (const hop of path.hops) {
          const key = `${hop.src_node_id}->${hop.dst_node_id}:${hop.relationship_type}`;
          if (!edgeSet.has(key)) {
            edgeSet.set(key, {
              id: hop.edge_id + ":" + key,
              source: hop.src_node_id,
              target: hop.dst_node_id,
              label: hop.relationship_type,
              type: "smoothstep",
              markerEnd: { type: MarkerType.ArrowClosed, color: "#5F6368" },
              style: { stroke: "#80868B", strokeWidth: 1.5 },
              labelStyle: { fill: "#5F6368", fontSize: 10, fontWeight: 500 },
              labelBgStyle: { fill: "#FFFFFF", fillOpacity: 0.9 },
            });
          }
        }
      }
    }

    const byColumn = new Map<number, string[]>();
    for (const [id, info] of nodeMap.entries()) {
      const col = isUpstream ? -info.depth : info.depth;
      const bucket = byColumn.get(col) ?? [];
      bucket.push(id);
      byColumn.set(col, bucket);
    }

    const sortedCols = Array.from(byColumn.keys()).sort((a, b) => a - b);
    const colIndexMap = new Map<number, number>();
    sortedCols.forEach((c, idx) => colIndexMap.set(c, idx));

    const rfNodes: Node<AssetNodeData>[] = [];
    for (const [id, info] of nodeMap.entries()) {
      const col = isUpstream ? -info.depth : info.depth;
      const colIdx = colIndexMap.get(col) ?? 0;
      const list = byColumn.get(col) ?? [];
      const rowIdx = list.indexOf(id);

      rfNodes.push({
        id,
        type: "assetNode",
        position: { x: colIdx * 320, y: rowIdx * 145 },
        data: {
          canonical: info.node,
          isRoot: info.depth === 0,
          hopDepth: info.depth,
          ownerAvailable: info.ownerAvail,
        },
      });
    }

    const visibleIds = new Set(rfNodes.map((n) => n.id));
    const rfEdges = Array.from(edgeSet.values()).filter(
      (e) => visibleIds.has(e.source) && visibleIds.has(e.target)
    );
    return { nodes: rfNodes, edges: rfEdges };
  }, [traversal]);

  if (!traversal || !traversal.root_node) {
    return (
      <div className="h-[540px] flex items-center justify-center bg-[#F8F9FA] border border-[#DADCE0] rounded-lg text-sm text-[#5F6368]">
        Select a canonical asset or run Graph Sync to visualize lineage & blast radius.
      </div>
    );
  }

  return (
    <div className="h-[540px] w-full bg-[#F8F9FA] border border-[#DADCE0] rounded-lg overflow-hidden">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        onNodeClick={(_, node) => onSelectNode(node.id)}
      >
        <Background color="#DADCE0" gap={20} size={1} />
        <Controls />
        <MiniMap
          nodeColor={(n) => ((n.data as AssetNodeData)?.isRoot ? "#1A73E8" : "#DADCE0")}
          maskColor="rgba(248, 249, 250, 0.7)"
        />
      </ReactFlow>
    </div>
  );
}
