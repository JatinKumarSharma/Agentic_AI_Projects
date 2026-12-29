import {
  LayoutDashboard,
  Folder,
  Image,
  UserRound,
  Settings,
  ShieldAlert,
  Upload,
  Clapperboard,
  Timer,
  Film,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useProjectState } from "@/store/useStore";

const navItems = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/projects", label: "Projects", icon: Folder },
  { href: "/assets", label: "Asset Library", icon: Image },
  { href: "/characters", label: "Characters", icon: UserRound },
  { href: "/scenes", label: "Scenes", icon: Clapperboard },
  { href: "/timeline", label: "Animation Timeline", icon: Timer },
  { href: "/render", label: "Render Queue", icon: Film },
  { href: "/approvals", label: "Approvals", icon: ShieldAlert },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function Sidebar({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const { projects, setActiveProject } = useProjectState();

  return (
    <aside
      className={`fixed inset-y-0 left-0 z-30 w-64 bg-background border-r transform transition-transform duration-300 ease-in-out ${
        isOpen ? "translate-x-0" : "-translate-x-full"
      }`}
    >
      <div className="flex h-full flex-col">
        <div className="flex h-16 items-center justify-between border-b px-4">
          <div className="flex items-center gap-2">
            <div className="h-6 w-6 rounded bg-primary p-0.5">
              <Clapperboard className="h-4 w-4 text-primary-foreground" />
            </div>
            <span className="text-sm font-semibold">PVSE</span>
          </div>
          <button
            onClick={onClose}
            className="rounded-md p-2 text-muted-foreground hover:bg-accent hover:text-accent-foreground"
            aria-label="Close sidebar"
          >
            <svg
            xmlns="http://www.w3.org/2000/svg"
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <line x1="18" y1="6" x2="6" y2="18"></line>
            <line x1="6" y1="6" x2="18" y2="18"></line>
          </svg>
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto space-y-1 p-3">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.href}
                onClick={() => {
                  navigate(item.href);
                  onClose();
                }}
                className="flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors"
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="border-t p-3">
          <h3 className="px-3 text-xs font-medium text-muted-foreground">Projects</h3>
          <div className="space-y-1 pt-2">
            {projects.map((project) => (
              <button
                key={project.project_id}
                onClick={() => {
                  setActiveProject(project.project_id);
                  navigate(`/projects/${project.project_id}`);
                  onClose();
                }}
                className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-xs transition-colors hover:bg-accent"
              >
                <div className="h-2 w-2 rounded-full bg-primary" />
                <span className="truncate">{project.name}</span>
              </button>
            ))}
            <button
              onClick={() => navigate("/projects/new")}
              className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-xs text-primary transition-colors hover:bg-accent"
            >
              <Upload className="h-3 w-3" />
              <span>New Project</span>
            </button>
          </div>
        </div>
      </div>
    </aside>
  );
}
