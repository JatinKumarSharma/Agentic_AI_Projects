import {
  ShieldAlert,
  CheckCircle2,
  AlertCircle,
  Mail,
  Edit,
  ArrowRight,
} from "lucide-react";
import { useState } from "react";

export function ApprovalsPage() {
  const [filter, setFilter] = useState<"all" | "pending" | "approved" | "rejected" | "changes_requested">("all");

  const mockApprovals = [
    {
      id: "approval-1",
      objectType: "Scene",
      objectId: "scene-001",
      objectName: "Opening Shot",
      decision: "pending",
      requestedBy: "Sarah Chen",
      requestedAt: "2 hours ago",
      comments: "",
      priority: "high",
    },
    {
      id: "approval-2",
      objectType: "Asset Version",
      objectId: "asset-v1.2",
      objectName: "Hero Character v1.2.0",
      decision: "approved",
      requestedBy: "Mike Rodriguez",
      requestedAt: "5 hours ago",
      comments: "Looks great, approved for production",
      priority: "normal",
    },
    {
      id: "approval-3",
      objectType: "Character Design",
      objectId: "char-003",
      objectName: "Villain Concept",
      decision: "changes_requested",
      requestedBy: "Alex Kim",
      requestedAt: "1 day ago",
      comments: "Needs more menacing expression, adjust eye color",
      priority: "high",
    },
    {
      id: "approval-4",
      objectType: "Final Render",
      objectId: "render-001",
      objectName: "Final Cut v1",
      decision: "pending",
      requestedBy: "Sarah Chen",
      requestedAt: "3 hours ago",
      comments: "",
      priority: "urgent",
    },
  ];

  const filtered = filter === "all"
    ? mockApprovals
    : mockApprovals.filter((a) => a.decision === filter);

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Approvals</h1>
          <p className="text-muted-foreground">
            Review and approve creative assets and scenes
          </p>
        </div>
        <button
          className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow hover:bg-primary/90"
        >
          <Mail className="h-3 w-3" /> Request Approval
        </button>
      </div>

      <div className="flex gap-2">
        {["all", "pending", "approved", "rejected", "changes_requested"].map((f) => (
          <button
            key={f}
            onClick={() => setFilter(filter === f ? "all" : (f as any))}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
              filter === f
                ? "bg-primary text-primary-foreground"
                : "bg-secondary text-secondary-foreground hover:bg-secondary/80"
            }`}
          >
            {f.replace(/_/g, " ").charAt(0).toUpperCase() + f.slice(1)}
          </button>
        ))}
      </div>

      <div className="rounded-xl border bg-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs font-semibold text-muted-foreground">
                <th className="pb-4 pl-6">Request</th>
                <th className="pb-4">Type</th>
                <th className="pb-4">Decision</th>
                <th className="pb-4">Requested By</th>
                <th className="pb-4">Priority</th>
                <th className="pb-4">Time</th>
                <th className="pb-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((approval) => (
                <tr
                  key={approval.id}
                  className="border-b hover:bg-accent/50 transition-colors"
                >
                  <td className="py-4 pl-6">
                    <div className="flex items-center gap-3">
                      <div className="h-10 w-10 rounded bg-muted flex items-center justify-center">
                        <ShieldAlert className="h-5 w-5 text-muted-foreground" />
                      </div>
                      <div>
                        <p className="font-medium">{approval.objectName}</p>
                        <p className="text-xs text-muted-foreground">{approval.objectId}</p>
                      </div>
                    </div>
                  </td>
                  <td className="py-4">
                    <span className="text-xs capitalize">{approval.objectType}</span>
                  </td>
                  <td className="py-4">
                    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium ${
                      approval.decision === "approved"
                        ? "bg-green-100 text-green-700"
                        : approval.decision === "rejected"
                        ? "bg-red-100 text-red-700"
                        : approval.decision === "changes_requested"
                        ? "bg-yellow-100 text-yellow-700"
                        : "bg-blue-100 text-blue-700"
                    }`}>
                      {approval.decision.replace(/_/g, " ")}
                    </span>
                  </td>
                  <td className="py-4">
                    <div>
                      <p className="text-xs font-medium">{approval.requestedBy}</p>
                      <p className="text-xs text-muted-foreground">{approval.requestedAt}</p>
                    </div>
                  </td>
                  <td className="py-4">
                    <span className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-xs font-medium ${
                      approval.priority === "urgent"
                        ? "bg-red-100 text-red-700"
                        : approval.priority === "high"
                        ? "bg-orange-100 text-orange-700"
                        : "bg-slate-100 text-slate-700"
                    }`}>
                      {approval.priority}
                    </span>
                  </td>
                  <td className="py-4">
                    <p className="text-xs text-muted-foreground">{approval.requestedAt}</p>
                  </td>
                  <td className="py-4 text-right">
                    <div className="flex items-center gap-2">
                      {approval.decision === "pending" && (
                        <>
                          <button
                            className="p-2 text-green-600 hover:bg-green-50 hover:text-green-700 rounded"
                            title="Approve"
                          >
                            <CheckCircle2 className="h-3 w-3" />
                          </button>
                          <button
                            className="p-2 text-red-600 hover:bg-red-50 hover:text-red-700 rounded"
                            title="Reject"
                          >
                            <AlertCircle className="h-3 w-3" />
                          </button>
                          <button
                            className="p-2 text-yellow-600 hover:bg-yellow-50 hover:text-yellow-700 rounded"
                            title="Request Changes"
                          >
                            <Edit className="h-3 w-3" />
                          </button>
                        </>
                      )}
                      <button className="p-2 text-muted-foreground hover:text-primary rounded" title="View Details">
                        <ArrowRight className="h-3 w-3" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-muted-foreground">
                    No approval requests found
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Comments section for selected approval */}
      <div className="rounded-xl border bg-card p-6">
        <h2 className="text-lg font-semibold mb-4">Add Decision Comments</h2>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-2">Comments</label>
            <textarea
              className="w-full rounded-md border p-3"
              rows={4}
              placeholder="Provide feedback for the creator..."
            />
          </div>
          <div className="flex items-center justify-end gap-2">
            <button className="rounded-md border px-4 py-2 text-sm hover:bg-accent">
              Cancel
            </button>
            <button className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground shadow hover:bg-primary/90">
              Submit Decision
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
