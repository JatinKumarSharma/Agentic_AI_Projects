import {
  Play,
  Pause,
  StopCircle,
  ChevronLeft,
} from "lucide-react";
import { useState } from "react";

const TOTAL_FRAMES = 180;
const FPS = 30;

export function TimelineEditorPage() {
  const [currentFrame, setCurrentFrame] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [zoomLevel, setZoomLevel] = useState(1);
  const [selectedLayer, setSelectedLayer] = useState<string | null>(null);

  const animationTracks = [
    {
      id: "track-1",
      layerName: "Hero Character",
      shot: "Shot 01",
      color: "bg-blue-500",
      keyframes: [0, 30, 60, 90, 120],
      property: "position",
    },
    {
      id: "track-2",
      layerName: "Background",
      shot: "Shot 01",
      color: "bg-purple-500",
      keyframes: [0, 90, 180],
      property: "opacity",
    },
    {
      id: "track-3",
      layerName: "Villain",
      shot: "Shot 02",
      color: "bg-red-500",
      keyframes: [60, 120, 180],
      property: "rotation",
    },
  ];

  const frameWidth = 4;
  const visibleFrames = Math.floor(window.innerWidth / (frameWidth * zoomLevel));
  const timelineWidth = TOTAL_FRAMES * frameWidth * zoomLevel;

  const handlePlayheadClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const frame = Math.floor((x / (frameWidth * zoomLevel)));
    setCurrentFrame(Math.max(0, Math.min(TOTAL_FRAMES, frame)));
  };

  return (
    <div className="flex flex-col h-full gap-4">
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2 rounded-md border px-3 py-2">
            <button
              onClick={() => setIsPlaying(false)}
              className="p-2 text-muted-foreground hover:bg-accent"
              title="Rewind"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              onClick={() => setIsPlaying(!isPlaying)}
              className="p-2 text-muted-foreground hover:bg-accent"
              title={isPlaying ? "Pause" : "Play"}
            >
              {isPlaying ? (
                <Pause className="h-4 w-4" />
              ) : (
                <Play className="h-4 w-4" />
              )}
            </button>
            <button
              onClick={() => {
                setCurrentFrame(0);
                setIsPlaying(false);
              }}
              className="p-2 text-muted-foreground hover:bg-accent"
              title="Stop"
            >
              <StopCircle className="h-4 w-4" />
            </button>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-sm font-mono text-muted-foreground">
              {currentFrame.toString().padStart(3, "0")} / {TOTAL_FRAMES}
            </span>
            <span className="text-xs text-muted-foreground">
              {Math.floor(currentFrame / FPS)}s
            </span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setZoomLevel(Math.max(0.5, zoomLevel - 0.25))}
            className="p-2 text-xs text-muted-foreground hover:bg-accent rounded"
          >
            - Zoom
          </button>
          <span className="text-xs font-medium text-muted-foreground">{Math.round(zoomLevel * 100)}%</span>
          <button
            onClick={() => setZoomLevel(Math.min(2, zoomLevel + 0.25))}
            className="p-2 text-xs text-muted-foreground hover:bg-accent rounded"
          >
            + Zoom
          </button>
        </div>
      </div>

      {/* Timeline Container */}
      <div
        id="timeline-container"
        className="relative flex-1 min-h-[400px] bg-background border rounded-xl overflow-hidden flex flex-col"
        onMouseDown={handlePlayheadClick}
      >
        {/* Ruler */}
        <div className="h-10 border-b flex items-center justify-between px-4 text-xs text-muted-foreground select-none">
          {Array.from({ length: Math.ceil(visibleFrames / 30) + 2 }).map((_, i) => {
            const frame = i * 30;
            return (
              <div
                key={frame}
                className="w-24 flex flex-col items-center"
                style={{
                  width: `${30 * frameWidth * zoomLevel}px`,
                }}
              >
                <div className="h-1 w-px border-t" />
                <span>{frame}</span>
              </div>
            );
          })}
        </div>

        {/* Tracks */}
        <div className="flex-1 overflow-x-auto overflow-y-hidden py-2">
          <div className={`flex w-[${timelineWidth}px] min-w-full`}>
            {/* Track Labels (sticky left) */}
            <div className="sticky left-0 bg-background z-10 flex flex-col gap-1 pl-4">
              <div className="h-10 border-r flex items-center pl-2 text-xs font-medium text-muted-foreground">
                Playhead
              </div>
              {animationTracks.map((track) => (
                <div
                  key={track.id}
                  className="h-16 border-r flex items-center pl-2 text-xs font-medium text-muted-foreground hover:bg-accent/50 cursor-pointer group"
                  onClick={() => setSelectedLayer(selectedLayer === track.id ? null : track.id)}
                >
                  {track.layerName}
                </div>
              ))}
            </div>

            {/* Track Content */}
            <div className="flex flex-col gap-1 pl-4">
              {/* Playhead Track */}
              <div className="h-10 relative">
                <div
                  className="absolute left-[50%] top-0 bottom-0 w-px bg-primary z-20"
                  style={{
                    left: `${(currentFrame * frameWidth * zoomLevel) - (frameWidth * zoomLevel / 2)}px`,
                  }}
                />
                <div
                  className="absolute -top-4 left-[50%] w-4 h-4 rounded-full bg-primary border-2 border-background z-30"
                  style={{
                    transform: `translateX(-50%)`,
                    left: `${currentFrame * frameWidth * zoomLevel}px`,
                  }}
                />
              </div>

              {animationTracks.map((track) => (
                <div
                  key={track.id}
                  className="h-16 relative"
                  style={{
                    borderLeft: selectedLayer === track.id ? "2px solid rgba(59, 130, 246, 0.3)" : "none",
                  }}
                >
                  {/* Track bar */}
                  <div className="absolute left-0 top-4 bottom-4 w-px border-dashed border-border/50" />
                  {/* Keyframes */}
                  {track.keyframes.map((kf) => (
                    <div
                      key={kf}
                      className="absolute top-4 z-10"
                      style={{
                        left: `${kf * frameWidth * zoomLevel}px`,
                      }}
                    >
                      <div
                        className="w-3 h-3 rounded-full border-2 border-white shadow-sm transition-all duration-100"
                        style={{
                          backgroundColor: track.color.replace("500", "500"),
                          transform: selectedLayer === track.id ? "scale(1.2)" : "scale(1)",
                        }}
                      />
                      <div
                        className={`absolute -top-8 left-1/2 -translate-x-1/2 whitespace-nowrap px-1.5 py-0.5 rounded text-xs text-muted-foreground bg-background border border-border/50 opacity-0 group-hover:opacity-100 transition-opacity`}
                      >
                        Frame {kf}
                      </div>
                    </div>
                  ))}
                  {/* Interpolation line between keyframes */}
                  {track.keyframes.length > 1 && (
                    <div
                      className="absolute top-6 left-[0px] right-0 h-px bg-border/50"
                      style={{
                        left: `${track.keyframes[0] * frameWidth * zoomLevel}px`,
                        width: `${(track.keyframes[track.keyframes.length - 1] - track.keyframes[0]) * frameWidth * zoomLevel}px`,
                      }}
                    />
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Bottom scrubber */}
        <div className="h-2 bg-muted flex items-center justify-center cursor-pointer">
          <div
            className="h-full bg-primary w-[2px] relative"
            style={{
              left: `${(currentFrame * frameWidth * zoomLevel) % timelineWidth}px`,
            }}
          />
        </div>
      </div>
    </div>
  );
}
