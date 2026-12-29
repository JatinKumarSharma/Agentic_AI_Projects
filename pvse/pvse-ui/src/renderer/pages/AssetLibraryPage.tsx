import { Image as ImageIcon, Plus } from "lucide-react";
import { useState } from "react";

export function AssetLibraryPage() {
  const [view, setView] = useState<"grid" | "list">("grid");
  const [filter, setFilter] = useState<"all" | "character" | "environment" | "prop">("all");
  const [search, setSearch] = useState("");

  const mockAssets = [
    {
      id: "1",
      name: "Hero Character",
      type: "character" as const,
      thumbnail: "https://api.dicebear.com/7.x/avataaars/svg?seed=Hero",
      version: "v1.2.0",
      status: "approved" as const,
      tags: ["hero", "main", "character"],
    },
    {
      id: "2",
      name: "Villain Character",
      type: "character" as const,
      thumbnail: "https://api.dicebear.com/7.x/avataaars/svg?seed=Villain",
      version: "v1.0.0",
      status: "review" as const,
      tags: ["villain", "antagonist"],
    },
    {
      id: "3",
      name: "Fantasy Castle",
      type: "environment" as const,
      thumbnail: "https://api.dicebear.com/7.x/notionists/svg?seed=Castle",
      version: "v2.1.0",
      status: "approved" as const,
      tags: ["environment", "castle", "fantasy"],
    },
    {
      id: "4",
      name: "Magic Sword",
      type: "prop" as const,
      thumbnail: "https://api.dicebear.com/7.x/avataaars/svg?seed=Sword",
      version: "v1.0.0",
      status: "approved" as const,
      tags: ["prop", "weapon", "magic"],
    },
    {
      id: "5",
      name: "Dark Forest",
      type: "environment" as const,
      thumbnail: "https://api.dicebear.com/7.x/notionists/svg?seed=Forest",
      version: "v1.5.0",
      status: "draft" as const,
      tags: ["environment", "forest", "dark"],
    },
  ];

  const filteredAssets = mockAssets.filter(
    (a) =>
      (filter === "all" || a.type === filter) &&
      a.name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Asset Library</h1>
          <p className="text-muted-foreground">
            Manage characters, environments, and props
          </p>
        </div>
        <button
          className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow hover:bg-primary/90"
        >
          <Plus className="h-3 w-3" /> Import Asset
        </button>
      </div>

      <div className="flex flex-col md:flex-row gap-4">
        <div className="relative flex-1">
          <ImageIcon className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <input
            className="w-full rounded-md border pl-10 pr-4 py-2"
            placeholder="Search assets..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="flex gap-2">
          {["all", "character", "environment", "prop"].map((t) => (
            <button
              key={t}
              onClick={() => setFilter(filter === t ? "all" : (t as any))}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                filter === t
                  ? "bg-primary text-primary-foreground"
                  : "bg-secondary text-secondary-foreground hover:bg-secondary/80"
              }`}
            >
              {t.charAt(0).toUpperCase() + t.slice(1)}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setView("grid")}
            className={`p-2 rounded-md transition-colors ${
              view === "grid" ? "bg-primary text-primary-foreground" : "bg-secondary text-secondary-foreground"
            }`}
            title="Grid view"
          >
            <ImageIcon className="h-4 w-4" />
          </button>
          <button
            onClick={() => setView("list")}
            className={`p-2 rounded-md transition-colors ${
              view === "list" ? "bg-primary text-primary-foreground" : "bg-secondary text-secondary-foreground"
            }`}
            title="List view"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M3 3h18v18H3z"></path><path d="M3 3h9v9H3z"></path></svg>
          </button>
        </div>
      </div>

      {view === "grid" ? (
        <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6">
          {filteredAssets.map((asset) => (
            <AssetCard key={asset.id} asset={asset} />
          ))}
          {filteredAssets.length === 0 && (
            <div className="col-span-full rounded-xl border bg-card p-12 text-center">
              <p className="text-muted-foreground">No assets found</p>
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-xl border bg-card overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs font-semibold text-muted-foreground">
                <th className="pb-4 pl-6">Thumbnail</th>
                <th className="pb-4">Name</th>
                <th className="pb-4">Type</th>
                <th className="pb-4">Version</th>
                <th className="pb-4">Status</th>
                <th className="pb-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredAssets.map((asset) => (
                <tr
                  key={asset.id}
                  className="border-b hover:bg-accent/50 transition-colors"
                >
                  <td className="py-4 pl-6">
                    <img
                      src={asset.thumbnail}
                      alt={asset.name}
                      className="h-12 w-12 rounded-md object-cover"
                    />
                  </td>
                  <td className="py-4">
                    <p className="font-medium">{asset.name}</p>
                    <p className="text-xs text-muted-foreground">
                      {asset.tags.join(", ")}
                    </p>
                  </td>
                  <td className="py-4">
                    <span className="text-xs capitalize">{asset.type}</span>
                  </td>
                  <td className="py-4">
                    <p className="text-xs text-muted-foreground">{asset.version}</p>
                  </td>
                  <td className="py-4">
                    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium ${
                      asset.status === "approved"
                        ? "bg-green-100 text-green-700"
                        : asset.status === "review"
                        ? "bg-yellow-100 text-yellow-700"
                        : "bg-slate-100 text-slate-700"
                    }`}>
                      {asset.status}
                    </span>
                  </td>
                  <td className="py-4 text-right">
                    <button className="text-sm text-muted-foreground hover:text-primary">Use</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

interface AssetCardProps {
  asset: {
    id: string;
    name: string;
    type: string;
    thumbnail: string;
    version: string;
    status: string;
    tags: string[];
  };
}

function AssetCard({ asset }: AssetCardProps) {
  return (
    <div className="rounded-xl border p-4 hover:bg-accent transition-colors cursor-pointer group">
      <div className="aspect-video rounded-lg border overflow-hidden mb-3">
        <img
          src={asset.thumbnail}
          alt={asset.name}
          className="h-full w-full object-cover group-hover:scale-105 transition-transform duration-200"
        />
      </div>
      <h3 className="text-sm font-medium">{asset.name}</h3>
      <div className="flex items-center gap-1 text-xs text-muted-foreground mt-1">
        <span className="capitalize">{asset.type}</span>
        <span>·</span>
        <span>{asset.version}</span>
      </div>
      <div className="flex items-center gap-1 mt-2">
        <span className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-xs font-medium ${
          asset.status === "approved"
            ? "bg-green-100 text-green-700"
            : asset.status === "review"
            ? "bg-yellow-100 text-yellow-700"
            : "bg-slate-100 text-slate-700"
        }`}>
          {asset.status}
        </span>
      </div>
    </div>
  );
}
