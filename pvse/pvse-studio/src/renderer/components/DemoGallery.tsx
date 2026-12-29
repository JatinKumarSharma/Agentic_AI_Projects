import { useEffect, useState } from 'react';
import { Download, Film, Loader2 } from 'lucide-react';

interface DemoItem {
  file: string;
  title: string;
  badge: string;
  description: string;
  poster?: string;
}

export function DemoGallery() {
  const [items, setItems] = useState<DemoItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    fetch('/demos/manifest.json')
      .then((response) => (response.ok ? response.json() : null))
      .then((data: { items?: DemoItem[] } | null) => {
        if (alive && data && Array.isArray(data.items)) setItems(data.items);
      })
      .catch(() => undefined)
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        Loading demo videos…
      </div>
    );
  }
  if (items.length === 0) return null;

  return (
    <section className="space-y-4">
      <div>
        <h2 className="font-display text-xl font-semibold tracking-tight">Demo videos</h2>
        <p className="text-sm text-muted-foreground">
          Samples rendered by PVSE Studio — vector animation in seven languages, Building Studio and 3D Studio.
          They are shipped with the app and stay available offline.
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {items.map((item) => {
          const url = `/demos/${item.file}`;
          return (
            <figure
              key={item.file}
              className="overflow-hidden rounded-2xl border bg-card/85 text-left"
            >
              <video
                src={url}
                poster={item.poster ? `/demos/${item.poster}` : undefined}
                controls
                preload="none"
                playsInline
                className="aspect-video w-full bg-black/60"
              />
              <figcaption className="space-y-1 p-3">
                <div className="flex items-start justify-between gap-2">
                  <p className="inline-flex items-center gap-1.5 text-sm font-medium">
                    <Film className="h-3.5 w-3.5 shrink-0 text-primary" />
                    {item.title}
                  </p>
                  <span className="shrink-0 rounded-full bg-primary/15 px-2 py-0.5 text-[11px] font-semibold text-primary">
                    {item.badge}
                  </span>
                </div>
                <p className="text-[11px] leading-relaxed text-muted-foreground">{item.description}</p>
                <a
                  href={url}
                  download={item.file}
                  className="inline-flex max-w-full items-center gap-1 break-all text-[11px] text-primary underline underline-offset-4"
                >
                  <Download className="h-3 w-3 shrink-0" />
                  <span>Download {item.file}</span>
                </a>
              </figcaption>
            </figure>
          );
        })}
      </div>
    </section>
  );
}
