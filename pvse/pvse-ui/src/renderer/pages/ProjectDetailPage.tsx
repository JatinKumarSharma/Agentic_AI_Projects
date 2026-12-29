import { useParams, useNavigate } from "react-router-dom";
import { useState, useEffect } from "react";
import { useProjectState, useSceneState } from "@/store/useStore";
import { sceneApi } from "@/services/api";
import { Plus, Clapperboard, RefreshCw } from "lucide-react";
import type { Scene } from "@/types";

export function ProjectDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { projects, setActiveProject } = useProjectState();
  const { scenes, setScenes, setActiveScene } = useSceneState();
  const [loading, setLoading] = useState(true);

  const handleCreateScene = async () => {
    if (!id) return;
    const title = prompt("Scene title:");
    if (!title) return;
    try {
      const scene = await sceneApi.create({
        title,
        duration_frames: 90,
        frame_rate: 30,
        canvas_width: 1920,
        canvas_height: 1080,
        vsdl_document: {
          project_id: id,
          scene_id: crypto.randomUUID(),
          canvas: { width: 1920, height: 1080, frame_rate: 30 },
          shots: [],
        },
      });
      navigate(`/scenes/${scene.scene_id}/editor`);
    } catch (err) {
      alert("Failed to create scene");
    }
  };

  useEffect(() => {
    const loadScenes = async () => {
      if (!id) return;
      try {
        const data = await sceneApi.list(id);
        setScenes(data);
      } catch (err) {
        setScenes([]);
      } finally {
        setLoading(false);
      }
    };
    loadScenes();
  }, [id, setScenes]);

  const project = projects.find((p) => p.project_id === id);

  if (!project) {
    return (
      <div className="py-10 text-center">
        <h1 className="text-2xl font-bold">Project not found</h1>
        <button
          onClick={() => navigate("/projects")}
          className="mt-4 inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90"
        >
          <RefreshCw className="h-3 w-3" /> Back to Projects
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">{project.name}</h1>
          <p className="text-muted-foreground">
            {project.description || "No description"}
          </p>
        </div>
        <button
          onClick={handleCreateScene}
          className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow hover:bg-primary/90"
        >
          <Plus className="h-3 w-3" /> New Scene
        </button>
      </div>

      {loading ? (
        <div className="h-64 flex items-center justify-center">
          <RefreshCw className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : scenes.length === 0 ? (
        <div className="rounded-xl border bg-card p-12 text-center">
          <div className="mx-auto h-12 w-12 rounded-full bg-muted flex items-center justify-center mb-3">
            <Clapperboard className="h-6 w-6 text-muted-foreground" />
          </div>
          <h3 className="text-lg font-medium">No scenes yet</h3>
          <p className="text-muted-foreground mt-1">
            Create your first scene to start building your animation.
          </p>
          <button
            onClick={handleCreateScene}
            className="mt-4 inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow hover:bg-primary/90"
          >
            <Plus className="h-3 w-3" /> Create Scene
          </button>
        </div>
      ) : (
        <div className="rounded-xl border bg-card p-6 shadow-sm">
          <h2 className="text-lg font-semibold mb-4">Scenes</h2>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {scenes.map((scene: Scene) => (
              <div
                key={scene.scene_id}
                className="rounded-xl border p-5 hover:bg-accent transition-colors cursor-pointer"
                onClick={() => {
                  setActiveProject(project.project_id);
                  setActiveScene(scene.scene_id);
                  navigate(`/scenes/${scene.scene_id}/editor`);
                }}
              >
                <div className="flex items-center justify-between mb-3">
                  <h3 className="font-medium">{scene.title || "Untitled"}</h3>
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-700">
                    {scene.status}
                  </span>
                </div>
                <div className="flex items-center gap-2 text-xs text-muted-foreground mb-3">
                  <span>{scene.frame_rate} fps</span>
                  <span>{scene.duration_frames} frames</span>
                  <span>{scene.canvas_width}x{scene.canvas_height}</span>
                </div>
                <div className="flex items-center gap-2 text-sm">
                  <PlayIcon className="h-4 w-4 text-primary group-hover:text-primary/90" />
                  <span className="font-medium group-hover:text-primary/90">Open Editor</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function PlayIcon({ className }: { className?: string }) {
  return (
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
      className={className}
    >
      <polygon points="5 3 19 12 5 21 5 3" />
    </svg>
  );
}
