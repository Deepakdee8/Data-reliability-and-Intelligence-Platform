import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  GitBranch,
  LayoutDashboard,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import type { HealthStatus, Role } from "../types/graph";
import { useAuth } from "../context/AuthContext";

export type NavSection =
  | "overview"
  | "lineage"
  | "investigations"
  | "dq"
  | "recovery"
  | "sla"
  | "changes";

interface AppShellProps {
  activeSection: NavSection;
  onNavigate: (section: NavSection) => void;
  health: HealthStatus | null;
  children: React.ReactNode;
}

const NAV_ITEMS: Array<{
  id: NavSection;
  label: string;
  tag?: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: "overview", label: "Platform Overview", icon: LayoutDashboard },
  { id: "lineage", label: "Lineage & Blast Radius", tag: "DO-03", icon: GitBranch },
  { id: "investigations", label: "Pipeline Investigations", tag: "DO-01", icon: Activity },
  { id: "dq", label: "DQ Impact Intelligence", tag: "DO-02", icon: CheckCircle2 },
  { id: "recovery", label: "Recovery & L3 Approvals", tag: "DO-04", icon: ShieldCheck },
  { id: "sla", label: "Freshness & SLA Risk", tag: "DO-05", icon: Clock },
  { id: "changes", label: "Change & Release Gate", tag: "DO-06", icon: AlertTriangle },
];

const ROLES: Role[] = [
  "DataOpsEngineer",
  "OperationsLead",
  "ChangeApprover",
  "Viewer",
];

export function AppShell({
  activeSection,
  onNavigate,
  health,
  children,
}: AppShellProps) {
  const { auth, setRole } = useAuth();

  return (
    <div className="min-h-screen flex flex-col bg-[#F8F9FA] text-[#202124]">
      {/* GCP Console Light Top App Bar */}
      <header className="h-[52px] bg-white border-b border-[#DADCE0] px-4 flex items-center justify-between sticky top-0 z-20">
        <div className="flex items-center gap-3">
          <div className="w-7 h-7 rounded bg-[#1A73E8] text-white font-bold text-xs flex items-center justify-center">
            CO
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-[15px] font-medium text-[#202124]">
              ConnectedOps
            </span>
            <span className="text-xs text-[#5F6368] hidden sm:inline">
              Data Reliability &amp; Intelligence
            </span>
          </div>
          <span className="ml-2 px-2.5 py-0.5 text-xs bg-[#F1F3F4] text-[#3C4043] border border-[#DADCE0] rounded-full font-mono">
            {health?.gcp_project_id || "project-loading"} · {health?.gcp_region || "us-central1"}
          </span>
        </div>

        <div className="flex items-center gap-3">
          <div className="hidden md:flex items-center gap-1.5 text-xs text-[#5F6368]">
            <UserCheck className="w-3.5 h-3.5 text-[#1A73E8]" />
            <span>{auth.user}</span>
          </div>
          <label className="flex items-center gap-1.5 text-xs text-[#5F6368]">
            <span className="font-medium">Role:</span>
            <select
              value={auth.role}
              onChange={(e) => setRole(e.target.value as Role)}
              className="bg-white border border-[#DADCE0] rounded px-2 py-1 text-xs font-medium text-[#202124] focus:outline-none focus:border-[#1A73E8]"
            >
              {ROLES.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </label>
        </div>
      </header>

      <div className="flex flex-1 min-h-0">
        {/* GCP Left Navigation Drawer */}
        <aside className="w-60 bg-white border-r border-[#DADCE0] py-3 shrink-0 hidden md:block">
          <div className="px-4 pb-2 text-[11px] font-semibold uppercase tracking-wider text-[#5F6368]">
            DataOps Control Plane
          </div>
          <nav className="space-y-0.5 px-2">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeSection === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onNavigate(item.id)}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded text-[13px] transition-colors ${
                    active
                      ? "bg-[#E8F0FE] text-[#1A73E8] font-medium"
                      : "text-[#3C4043] hover:bg-[#F1F3F4]"
                  }`}
                >
                  <span className="flex items-center gap-2.5 truncate">
                    <Icon
                      className={`w-4 h-4 shrink-0 ${
                        active ? "text-[#1A73E8]" : "text-[#5F6368]"
                      }`}
                    />
                    <span className="truncate">{item.label}</span>
                  </span>
                  {item.tag && (
                    <span
                      className={`text-[10px] font-mono px-1.5 py-0.5 rounded ${
                        active
                          ? "bg-white text-[#1A73E8]"
                          : "bg-[#F1F3F4] text-[#5F6368]"
                      }`}
                    >
                      {item.tag}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </aside>

        <main className="flex-1 p-6 overflow-auto">{children}</main>
      </div>
    </div>
  );
}
