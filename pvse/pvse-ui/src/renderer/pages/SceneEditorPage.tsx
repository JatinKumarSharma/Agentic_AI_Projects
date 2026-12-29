import {
  ArrowLeft,
  Layers,
  Crop,
  Trash2,
  Plus,
} from "lucide-react";
import { useParams, useNavigate } from "react-router-dom";
import { useState, useRef, useEffect } from "react";
import { useCanvasState, useEditorState } from "@/store/useStore";
import type { LayerInstance } from "@/types";

interface LayerControlProps {
  layer: LayerInstance;
  index: number;
  onUpdate: (updates: Partial<LayerInstance>) => void;
  onRemove: () => void;
  onSelect: () => void;
}

function LayerControl({ layer, index, onUpdate, onRemove, onSelect }: LayerControlProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [x, setX] = useState(layer.asset_ref.transform?.position?.x ?? 0);
  const [y, setY] = useState(layer.asset_ref.transform?.position?.y ?? 0);
  const [scale, setScale] = useState(layer.asset_ref.transform?.scale?.x ?? 1);
  const [opacity, setOpacity] = useState(layer.opacity ?? 1);
  const [rotation, setRotation] = useState(layer.asset_ref.transform?.rotation ?? 0);

  return (
    <div className="flex items-center gap-2 p-2 rounded-lg border border-border/50 bg-card/50 mb-2">
      <button
        onClick={onSelect}
        className="w-2 h-2 rounded-full border border-primary bg-background"
        aria-label="Select layer"
      />
      <div className="flex-1 overflow-hidden">
        <div className="flex items-center gap-1 text-xs font-medium truncate">
          <span className="text-muted-foreground">L{index + 1}</span>
          <span>{String(layer.asset_ref.version)}</span>
        </div>
      </div>
      <div className="flex items-center gap-1">
        <button
          onClick={() => {
            setIsEditing(true);
          }}
          className="p-1 text-xs text-muted-foreground hover:bg-accent hover:text-accent-foreground rounded"
          title="Edit transform"
        >
          <Crop className="h-3 w-3" />
        </button>
        <button
          onClick={onRemove}
          className="p-1 text-xs text-muted-foreground hover:bg-destructive/10 hover:text-destructive rounded"
          title="Remove layer"
        >
          <Trash2 className="h-3 w-3" />
        </button>
      </div>
      {isEditing && (
        <div className="mt-2 p-3 rounded-lg border bg-muted/50 space-y-2">
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-xs text-muted-foreground block mb-1">X</label>
              <input
                type="number"
                value={x}
                onChange={(e) => setX(Number(e.target.value))}
                className="w-full rounded border px-2 py-1 text-xs"
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground block mb-1">Y</label>
              <input
                type="number"
                value={y}
                onChange={(e) => setY(Number(e.target.value))}
                className="w-full rounded border px-2 py-1 text-xs"
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground block mb-1">Scale</label>
              <input
                type="number"
                step="0.1"
                value={scale}
                onChange={(e) => setScale(Number(e.target.value))}
                className="w-full rounded border px-2 py-1 text-xs"
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground block mb-1">Rotation</label>
              <input
                type="number"
                step="1"
                value={rotation}
                onChange={(e) => setRotation(Number(e.target.value))}
                className="w-full rounded border px-2 py-1 text-xs"
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground block mb-1">Opacity</label>
              <input
                type="range"
                min="0"
                max="1"
                step="0.1"
                value={opacity}
                onChange={(e) => setOpacity(parseFloat(e.target.value))}
                className="w-full h-1"
              />
            </div>
            <div>
              <button
                onClick={() => {
                  onUpdate({
                    asset_ref: {
                      ...layer.asset_ref,
                      transform: {
                        position: { x, y },
                        rotation,
                        scale: { x: scale, y: scale },
                      },
                    },
                    opacity,
                  });
                  setIsEditing(false);
                }}
                className="w-full rounded bg-primary px-2 py-1 text-xs text-primary-foreground shadow hover:bg-primary/90"
              >
                Apply
              </button>
              <button
                onClick={() => setIsEditing(false)}
                className="w-full rounded border px-2 py-1 text-xs text-muted-foreground hover:bg-accent"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export function SceneEditorPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { vsdlScene, selectedElement, setSelectedElement, setVsdlScene } = useCanvasState();
  const { addShot, addLayerToShot, updateLayerInShot, removeLayerFromShot, removeShot } = useEditorState();

  const canvasRef = useRef<HTMLDivElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState<{ x: number; y: number } | null>(null);
  const [selectedLayer, setSelectedLayer] = useState<{ shotId: string; layerId: string } | null>(null);
  const [canvasPos, setCanvasPos] = useState<{ x: number; y: number }>({ x: 0, y: 0 });

  // Mock assets for layer creation
  const mockAssets = [
    { id: "asset-1", name: "Hero Character", path: "https://api.dicebear.com/7.x/avataaars/svg?seed=Hero" },
    { id: "asset-2", name: "Villain", path: "https://api.dicebear.com/7.x/avataaars/svg?seed=Villain" },
    { id: "asset-3", name: "Castle", path: "https://api.dicebear.com/7.x/notionists/svg?seed=Castle" },
  ];

  useEffect(() => {
    if (!vsdlScene && id) {
      const newScene = {
        project_id: id,
        scene_id: crypto.randomUUID(),
        canvas: { width: 1920, height: 1080, frame_rate: 30 },
        shots: [
          {
            shot_id: crypto.randomUUID(),
            start_frame: 0,
            end_frame: 60,
            camera: {
              type: "static",
              field_of_view: 60,
            },
            layers: [],
          },
        ],
      };
      setVsdlScene(newScene as any);
    }
  }, [vsdlScene, id, setVsdlScene]);

  const handleAddShot = () => {
    if (!vsdlScene) return;
    const shot: any = {
      shot_id: crypto.randomUUID(),
      start_frame: vsdlScene.shots.length * 60,
      end_frame: (vsdlScene.shots.length + 1) * 60,
      camera: { type: "static", field_of_view: 60 },
      layers: [],
    };
    addShot(shot);
  };

  const handleAddLayer = (asset: any) => {
    if (!vsdlScene || !selectedElement?.id) return;
    const shotId = selectedElement.id;
    const layer: LayerInstance = {
      layer_id: crypto.randomUUID(),
      asset_ref: {
        asset_id: asset.id as any,
        version: "v1.0.0",
        transform: {
          position: { x: 0, y: 0 },
          scale: { x: 1, y: 1 },
        },
        opacity: 1,
      },
    };
    addLayerToShot(shotId, layer);
  };

  const handleRemoveShot = (shotId: string) => {
    removeShot(shotId);
    if (selectedLayer?.shotId === shotId) setSelectedLayer(null);
  };

  const handleRemoveLayer = (shotId: string, layerId: string) => {
    removeLayerFromShot(shotId, layerId);
    if (selectedLayer?.shotId === shotId && selectedLayer.layerId === layerId) {
      setSelectedLayer(null);
    }
  };

  const handleCanvasMouseDown = (e: React.MouseEvent) => {
    if (e.target === canvasRef.current) {
      setIsDragging(true);
      setDragStart({ x: e.clientX - canvasPos.x, y: e.clientY - canvasPos.y });
    }
  };

  const handleCanvasMouseMove = (e: MouseEvent) => {
    if (!isDragging || !dragStart) return;
    setCanvasPos({
      x: e.clientX - dragStart.x,
      y: e.clientY - dragStart.y,
    });
  };

  const handleCanvasMouseUp = () => {
    setIsDragging(false);
    setDragStart(null);
  };

  useEffect(() => {
    window.addEventListener("mousemove", handleCanvasMouseMove);
    window.addEventListener("mouseup", handleCanvasMouseUp);
    return () => {
      window.removeEventListener("mousemove", handleCanvasMouseMove);
      window.removeEventListener("mouseup", handleCanvasMouseUp);
    };
  }, [isDragging, dragStart, canvasPos]);

  if (!vsdlScene) {
    return (
      <div className="flex flex-col items-center justify-center h-full">
        <h1 className="text-2xl font-bold">Loading scene...</h1>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full gap-4">
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <button
            onClick={() => navigate(-1)}
            className="inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm hover:bg-accent"
          >
            <ArrowLeft className="h-4 w-4" /> Back
          </button>
          <h1 className="text-lg font-bold">Scene Editor</h1>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleAddShot}
            className="inline-flex items-center gap-2 rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground shadow hover:bg-primary/90"
          >
            <Plus className="h-3 w-3" /> Add Shot
          </button>
          <button
            onClick={() => {}}
            className="inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm hover:bg-accent"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg> Preview
          </button>
        </div>
      </div>

      <div className="flex flex-1 gap-4 min-h-[500px]">
        {/* Layer Panel (Left) */}
        <div className="w-72 flex-shrink-0 flex flex-col gap-2 border-r">
          <div className="p-3 border-b">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <Layers className="h-4 w-4" /> Layers
            </h2>
          </div>
          <div className="flex-1 overflow-y-auto p-2 space-y-1">
            {vsdlScene.shots.map((shot, shotIdx) => (
              <div key={shot.shot_id} className="mb-2">
                <div className="flex items-center justify-between mb-1 px-2 py-1 rounded bg-muted/50 text-xs font-medium">
                  <span>Shot {shotIdx + 1}</span>
                  <button
                    onClick={() => handleRemoveShot(shot.shot_id)}
                    className="text-xs text-muted-foreground hover:text-destructive"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
                <div className="pl-3 space-y-1">
                  {shot.layers.map((layer, layerIdx) => (
                    <LayerControl
                      key={layer.layer_id}
                      layer={layer}
                      index={layerIdx}
                      onSelect={() => {
                        setSelectedLayer({ shotId: shot.shot_id, layerId: layer.layer_id });
                        setSelectedElement({ type: "layer", id: layer.layer_id });
                      }}
                      onUpdate={(updates) => {
                        updateLayerInShot(shot.shot_id, layer.layer_id, updates);
                      }}
                      onRemove={() => handleRemoveLayer(shot.shot_id, layer.layer_id)}
                    />
                  ))}
                  {selectedLayer?.shotId === shot.shot_id && (
                    <div className="pt-2 border-t border-border/50">
                      <h3 className="text-xs font-semibold mb-2">Add Layer</h3>
                      <div className="space-y-1">
                        {mockAssets.map((asset) => (
                          <button
                            key={asset.id}
                            onClick={() => handleAddLayer(asset)}
                            className="w-full flex items-center justify-between rounded-md px-2 py-1.5 text-xs hover:bg-accent"
                          >
                            <span>{asset.name}</span>
                            <Plus className="h-3 w-3" />
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ))}
            {vsdlScene.shots.length === 0 && (
              <div className="text-center py-8 text-xs text-muted-foreground">
                No shots yet. Add a shot to begin.
              </div>
            )}
          </div>
        </div>

        {/* Canvas Area (Center) */}
        <div className="flex-1 relative bg-grid-[white:_16px_white,#000000:_16px_#000000]/5 rounded-xl border min-h-0 flex flex-col">
          <div
            ref={canvasRef}
            className="absolute inset-0 flex items-center justify-center overflow-hidden cursor-move"
            onMouseDown={handleCanvasMouseDown}
            style={{
              transform: `translate(${canvasPos.x}px, ${canvasPos.y}px)`,
            }}
          >
            <div
              className="relative"
              style={{
                width: vsdlScene.canvas.width,
                height: vsdlScene.canvas.height,
                backgroundColor: vsdlScene.canvas.background_color || "#000000",
              }}
            >
              {vsdlScene.shots.map((shot) => (
                <div
                  key={shot.shot_id}
                  className="absolute"
                  style={{
                    top: (shot.start_frame / vsdlScene.canvas.frame_rate) * 100,
                    width: "100%",
                    height: "100%",
                    opacity: 0.7,
                  }}
                >
                  {shot.layers.map((layer) => (
                    <div
                      key={layer.layer_id}
                      className="absolute cursor-move"
                      style={{
                        left: "50%",
                        top: "50%",
                        transform: `translate(-50%, -50%) translate(${layer.asset_ref.transform?.position?.x ?? 0}px, ${layer.asset_ref.transform?.position?.y ?? 0}px) rotate(${layer.asset_ref.transform?.rotation ?? 0}deg) scale(${layer.asset_ref.transform?.scale?.x ?? 1})`,
                        opacity: layer.opacity,
                        zIndex: layer.asset_ref.z_index ?? 0,
                      }}
                    >
                      <img
                        src={
                          layer.asset_ref.asset_id === "asset-1"
                            ? mockAssets[0].path
                            : layer.asset_ref.asset_id === "asset-2"
                            ? mockAssets[1].path
                            : mockAssets[2].path
                        }
                        alt="Layer asset"
                        className="rounded-lg shadow-lg"
                        style={{
                          width: 200 * (layer.asset_ref.transform?.scale?.x ?? 1),
                          height: 200 * (layer.asset_ref.transform?.scale?.y ?? 1),
                        }}
                      />
                      {selectedLayer?.shotId === shot.shot_id && selectedLayer.layerId === layer.layer_id && (
                        <div className="absolute inset-0 border-2 border-primary rounded-lg pointer-events-none" />
                      )}
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Properties Panel (Right) */}
        <div className="w-80 flex-shrink-0 flex flex-col gap-2 border-l">
          <div className="p-3 border-b">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <Crop className="h-4 w-4" /> Properties
            </h2>
          </div>
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {selectedElement?.type === "layer" && selectedLayer && (
              <>
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Transform</h3>
                  <div className="space-y-2">
                    <div>
                      <label className="text-xs text-muted-foreground block mb-1">Position X</label>
                      <input
                        type="number"
                        className="w-full rounded border px-2 py-1.5"
                        defaultValue={0}
                      />
                    </div>
                    <div>
                      <label className="text-xs text-muted-foreground block mb-1">Position Y</label>
                      <input
                        type="number"
                        className="w-full rounded border px-2 py-1.5"
                        defaultValue={0}
                      />
                    </div>
                    <div>
                      <label className="text-xs text-muted-foreground block mb-1">Rotation</label>
                      <input
                        type="number"
                        className="w-full rounded border px-2 py-1.5"
                        defaultValue={0}
                      />
                    </div>
                    <div>
                      <label className="text-xs text-muted-foreground block mb-1">Scale</label>
                      <input
                        type="number"
                        step="0.1"
                        className="w-full rounded border px-2 py-1.5"
                        defaultValue={1}
                      />
                    </div>
                    <div>
                      <label className="text-xs text-muted-foreground block mb-1">Opacity</label>
                      <input
                        type="range"
                        min="0"
                        max="1"
                        step="0.1"
                        className="w-full h-1.5 accent-primary"
                      />
                    </div>
                  </div>
                </div>
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Animation</h3>
                  <button
                    className="w-full flex items-center justify-between rounded-md border px-3 py-2 text-sm hover:bg-accent"
                  >
                    <span>Add Keyframe</span>
                    <Plus className="h-3 w-3" />
                  </button>
                </div>
              </>
            )}
            {selectedElement?.type === "shot" && (
              <>
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Shot Properties</h3>
                  <div>
                    <label className="text-xs text-muted-foreground block mb-1">Duration (frames)</label>
                    <input
                      type="number"
                      className="w-full rounded border px-2 py-1.5"
                    />
                  </div>
                </div>
              </>
            )}
            {!selectedElement && (
              <div className="flex flex-col items-center justify-center h-32 text-muted-foreground">
                <Crop className="h-8 w-8 mb-2 opacity-50" />
                <p className="text-sm">Select a layer or shot to edit properties</p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
