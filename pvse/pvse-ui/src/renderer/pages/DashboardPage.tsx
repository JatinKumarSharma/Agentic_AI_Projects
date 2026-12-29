import {
  LayoutDashboard,
  Clapperboard,
  Image,
  Film,
  Plus,
  Activity,
} from "lucide-react";
import { useProjectState } from "@/store/useStore";

interface StatCard {
  title: string;
  value: string | number;
  icon: React.ElementType;
  trend?: string;
  trendPositive?: boolean;
}

export function DashboardPage() {
  const { projects } = useProjectState();

  const stats: StatCard[] = [
    {
      title: "Total Projects",
      value: projects.length,
      icon: LayoutDashboard,
    },
    {
      title: "Active Scenes",
      value: 0,
      icon: Clapperboard,
      trend: "+2 this week",
      trendPositive: true,
    },
    {
      title: "Assets in Library",
      value: 0,
      icon: Image,
    },
    {
      title: "Render Jobs",
      value: 0,
      icon: Film,
    },
  ];

  const recentActivity = [
    { action: "Created scene", target: "Opening Shot", time: "2 min ago" },
    { action: "Uploaded asset", target: "Hero Character v1.2", time: "15 min ago" },
    { action: "Completed render", target: "Scene 03 Preview", time: "1 hour ago" },
    { action: "Approval requested", target: "Final Cut", time: "3 hours ago" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Dashboard</h1>
          <p className="text-muted-foreground">
            Overview of your PVSE projects and recent activity
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow hover:bg-primary/90">
            <Plus className="h-3 w-3" /> New Project
          </button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat) => (
          <div
            key={stat.title}
            className="rounded-xl border bg-card p-6 shadow-sm"
          >
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-muted-foreground">{stat.title}</p>
                <p className="text-2xl font-bold">{stat.value}</p>
                {stat.trend && (
                  <p className={`text-xs ${
                    stat.trendPositive ? "text-green-500" : "text-red-500"
                  }`}>
                    {stat.trend}
                  </p>
                )}
              </div>
              <div className="rounded-md bg-muted p-3">
                <stat.icon className="h-5 w-5 text-muted-foreground" />
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="rounded-xl border bg-card p-6 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold">Recent Activity</h2>
          <button className="text-sm text-primary hover:underline">View all</button>
        </div>
        <div className="space-y-3">
          {recentActivity.map((item, i) => (
            <div
              key={i}
              className="flex items-center gap-3 py-2 border-b border-border/50 last:border-0"
            >
              <div className="h-8 w-8 rounded-full bg-accent flex items-center justify-center text-xs font-medium">
                <Activity className="h-3 w-3" />
              </div>
              <div className="flex-1">
                <p className="text-sm font-medium">{item.action}</p>
                <p className="text-xs text-muted-foreground">{item.target}</p>
              </div>
              <span className="text-xs text-muted-foreground">{item.time}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border bg-background p-6 hover:bg-accent transition-colors cursor-pointer">
          <div className="rounded-md bg-accent p-3 mb-4">
            <Plus className="h-5 w-5 text-primary" />
          </div>
          <h3 className="text-sm font-medium">Create Project</h3>
          <p className="text-xs text-muted-foreground mt-1">
            Start a new visual storytelling project
          </p>
        </div>
        <div className="rounded-xl border bg-background p-6 hover:bg-accent transition-colors cursor-pointer">
          <div className="rounded-md bg-accent p-3 mb-4">
            <Image className="h-5 w-5 text-primary" />
          </div>
          <h3 className="text-sm font-medium">Import Asset</h3>
          <p className="text-xs text-muted-foreground mt-1">
            Upload characters, environments, props
          </p>
        </div>
        <div className="rounded-xl border bg-background p-6 hover:bg-accent transition-colors cursor-pointer">
          <div className="rounded-md bg-accent p-3 mb-4">
            <Clapperboard className="h-5 w-5 text-primary" />
          </div>
          <h3 className="text-sm font-medium">Create Scene</h3>
          <p className="text-xs text-muted-foreground mt-1">
            Build a new animated scene
          </p>
        </div>
      </div>
    </div>
  );
}
