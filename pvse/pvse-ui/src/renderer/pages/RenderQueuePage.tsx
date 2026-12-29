import {
  Film,
  StopCircle,
  RefreshCw,
  Download,
  Eye,
  Trash2,
  HardDrive,
} from "lucide-react";
import { useState } from "react";

export function RenderQueuePage() {
  const [view, setView] = useState<"grid" | "list">("list");
  const [filter, setFilter] = useState<"all" | "queued" | "running" | "completed" | "failed">("all");

  const mockJobs = [
    {
      id: "render-1",
      project: "Fantasy Short",
      scene: "Opening Shot",
      status: "completed" as const,
      progress: 100,
      frames: "120/120",
      duration: "2m 14s",
      output: "output_001.mp4",
      created: "2 hours ago",
    },
    {
      id: "render-2",
      project: "Fantasy Short",
      scene: "Castle Approach",
      status: "running" as const,
      progress: 65,
      frames: "78/120",
      duration: "1m 42s",
      output: null,
      created: "5 min ago",
    },
    {
      id: "render-3",
      project: "Character Intro",
      scene: "Hero Close-up",
      status: "queued" as const,
      progress: 0,
      frames: "0/90",
      duration: "--",
      output: null,
      created: "10 min ago",
    },
    {
      id: "render-4",
      project: "Fantasy Short",
      scene: "Villain Reveal",
      status: "failed" as const,
      progress: 0,
      frames: "45/120",
      duration: "0m 33s",
      output: null,
      created: "1 hour ago",
      error: "Out of memory at frame 45",
    },
  ];

  const filteredJobs = filter === "all" ? mockJobs : mockJobs.filter((j) => j.status === filter);

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Render Queue</h1>
          <p className="text-muted-foreground">
            Monitor and manage your render jobs
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setView("grid")}
            className={`p-2 rounded-md transition-colors ${
              view === "grid" ? "bg-primary text-primary-foreground" : "bg-secondary text-secondary-foreground"
            }`}
          >
            <Film className="h-4 w-4" />
          </button>
          <button
            onClick={() => setView("list")}
            className={`p-2 rounded-md transition-colors ${
              view === "list" ? "bg-primary text-primary-foreground" : "bg-secondary text-secondary-foreground"
            }`}
          >
            <HardDrive className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Status Filter */}
      <div className="flex gap-2">
        {["all", "queued", "running", "completed", "failed"].map((f) => (
          <button
            key={f}
            onClick={() => setFilter(filter === f ? "all" : (f as any))}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
              filter === f
                ? "bg-primary text-primary-foreground"
                : "bg-secondary text-secondary-foreground hover:bg-secondary/80"
            }`}
          >
            {f.charAt(0).toUpperCase() + f.slice(1)}
          </button>
        ))}
      </div>

      <div className="rounded-xl border bg-card overflow-hidden">
        {view === "list" ? (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs font-semibold text-muted-foreground">
                <th className="pb-4 pl-6">Job</th>
                <th className="pb-4">Project / Scene</th>
                <th className="pb-4">Status</th>
                <th className="pb-4">Progress</th>
                <th className="pb-4">Frames</th>
                <th className="pb-4">Time</th>
                <th className="pb-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredJobs.map((job) => (
                <tr
                  key={job.id}
                  className="border-b hover:bg-accent/50 transition-colors"
                >
                  <td className="py-4 pl-6">
                    <div className="flex items-center gap-3">
                      <div className="h-10 w-10 rounded bg-muted flex items-center justify-center">
                        <Film className="h-5 w-5 text-muted-foreground" />
                      </div>
                      <div>
                        <p className="font-medium">{job.scene}</p>
                        <p className="text-xs text-muted-foreground">{job.project}</p>
                      </div>
                    </div>
                  </td>
                  <td className="py-4">
                    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium ${
                      job.status === "completed"
                        ? "bg-green-100 text-green-700"
                        : job.status === "running"
                        ? "bg-blue-100 text-blue-700"
                        : job.status === "queued"
                        ? "bg-yellow-100 text-yellow-700"
                        : "bg-red-100 text-red-700"
                    }`}>
                      {job.status.charAt(0).toUpperCase() + job.status.slice(1)}
                    </span>
                  </td>
                  <td className="py-4">
                    <div className="w-full bg-secondary/50 rounded-full h-2">
                      <div
                        className={`h-full rounded-full transition-all duration-500 ${
                          job.status === "completed" ? "bg-green-500" :
                          job.status === "running" ? "bg-blue-500" :
                          job.status === "failed" ? "bg-red-500" : "bg-yellow-500"
                        }`}
                        style={{ width: `${job.progress}%` }}
                      />
                    </div>
                    <p className="text-xs text-muted-foreground mt-1">
                      {job.progress}%
                    </p>
                  </td>
                  <td className="py-4">
                    <p className="text-xs text-muted-foreground monospace">{job.frames}</p>
                  </td>
                  <td className="py-4">
                    <p className="text-xs text-muted-foreground">{job.duration}</p>
                  </td>
                  <td className="py-4 text-right">
                    <div className="flex items-center justify-end gap-2">
                      {job.output && (
                        <button className="text-sm text-primary hover:underline" title="Download">
                          <Download className="h-3 w-3" />
                        </button>
                      )}
                      {job.output && (
                        <button className="text-sm text-muted-foreground hover:text-primary" title="Preview">
                          <Eye className="h-3 w-3" />
                        </button>
                      )}
                      {job.status === "running" && (
                        <button className="text-sm text-destructive hover:text-destructive/90" title="Cancel">
                          <StopCircle className="h-3 w-3" />
                        </button>
                      )}
                      {job.status === "failed" && (
                        <button className="text-sm text-primary hover:text-primary/90" title="Retry">
                          <RefreshCw className="h-3 w-3" />
                        </button>
                      )}
                      <button className="text-sm text-muted-foreground hover:text-destructive" title="Delete">
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {filteredJobs.length === 0 && (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-muted-foreground">
                    No render jobs found
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        ) : (
          <div className="grid gap-4 p-4 md:grid-cols-2 lg:grid-cols-3">
            {filteredJobs.map((job) => (
              <div
                key={job.id}
                className="rounded-xl border p-4 hover:bg-accent/50 transition-colors"
              >
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <div className="h-8 w-8 rounded bg-muted flex items-center justify-center">
                      <Film className="h-4 w-4 text-muted-foreground" />
                    </div>
                    <h4 className="font-medium">{job.scene}</h4>
                  </div>
                  <span className={`text-xs font-medium capitalize ${
                    job.status === "completed" ? "text-green-600" :
                    job.status === "running" ? "text-blue-600" :
                    job.status === "queued" ? "text-yellow-600" : "text-red-600"
                  }`}>
                    {job.status}
                  </span>
                </div>
                <p className="text-xs text-muted-foreground mb-3">{job.project}</p>
                <div className="w-full bg-secondary/50 rounded-full h-2 mb-2">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      job.status === "completed" ? "bg-green-500" :
                      job.status === "running" ? "bg-blue-500" :
                      job.status === "failed" ? "bg-red-500" : "bg-yellow-500"
                    }`}
                    style={{ width: `${job.progress}%` }}
                  />
                </div>
                <div className="flex items-center justify-between text-xs text-muted-foreground mb-2">
                  <span>{job.frames}</span>
                  <span>{job.duration}</span>
                </div>
                <div className="flex gap-2">
                  {job.output && (
                    <button className="flex-1 rounded bg-primary px-3 py-1.5 text-xs text-primary-foreground shadow hover:bg-primary/90">
                      Download
                    </button>
                  )}
                  <button className="flex-1 rounded border px-3 py-1.5 text-xs text-muted-foreground hover:bg-accent">
                    {job.status === "running" ? "Cancel" : "Retry"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
