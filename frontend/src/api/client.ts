import type {
  CanonicalNode,
  GraphSyncReport,
  HealthStatus,
  KnowledgeQualityIssue,
  RelationshipType,
  Role,
  TraversalDirection,
  TraversalResult,
} from "../types/graph";

export interface AuthHeaders {
  user: string;
  role: Role;
}

async function requestJson<T>(
  path: string,
  auth: AuthHeaders,
  init: RequestInit = {}
): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-ConnectedOps-User": auth.user,
      "X-ConnectedOps-Role": auth.role,
      ...(init.headers || {}),
    },
  });

  if (!response.ok) {
    let message = `Request failed with HTTP ${response.status}`;
    try {
      const body = await response.json();
      message = body.message || body.detail || message;
    } catch {
      // ignore non-JSON body
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export const connectedOpsApi = {
  getHealth: (auth: AuthHeaders) =>
    requestJson<HealthStatus>("/api/v1/health", auth),

  syncGraph: (auth: AuthHeaders) =>
    requestJson<GraphSyncReport>("/api/v1/graph/sync", auth, { method: "POST" }),

  listNodes: (auth: AuthHeaders, assetType?: string) => {
    const params = new URLSearchParams();
    if (assetType) params.set("asset_type", assetType);
    const qs = params.toString();
    return requestJson<CanonicalNode[]>(
      `/api/v1/graph/nodes${qs ? `?${qs}` : ""}`,
      auth
    );
  },

  traverseGraph: (
    auth: AuthHeaders,
    params: {
      nodeId: string;
      direction: TraversalDirection;
      maxDepth: number;
      relationships: RelationshipType[];
    }
  ) => {
    const qs = new URLSearchParams({
      node_id: params.nodeId,
      direction: params.direction,
      max_depth: String(params.maxDepth),
    });
    for (const rel of params.relationships) {
      qs.append("rel", rel);
    }
    return requestJson<TraversalResult>(`/api/v1/graph/traverse?${qs}`, auth);
  },

  listQualityIssues: (auth: AuthHeaders) =>
    requestJson<KnowledgeQualityIssue[]>("/api/v1/graph/quality-issues", auth),
};
