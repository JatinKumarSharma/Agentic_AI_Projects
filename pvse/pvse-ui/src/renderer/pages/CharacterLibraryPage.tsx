import { Plus, Image, UserRound } from "lucide-react";
import { useState } from "react";

export function CharacterLibraryPage() {
  const [view, setView] = useState<"grid" | "list">("grid");
  const [search, setSearch] = useState("");

  const mockCharacters = [
    {
      id: "1",
      name: "Aria",
      role: "Hero",
      style: "clean_vector",
      thumbnail: "https://api.dicebear.com/7.x/avataaars/svg?seed=Aria",
      poses: 8,
      expressions: 6,
      status: "approved",
    },
    {
      id: "2",
      name: "Kairo",
      role: "Mentor",
      style: "flat",
      thumbnail: "https://api.dicebear.com/7.x/avataaars/svg?seed=Kairo",
      poses: 5,
      expressions: 4,
      status: "review",
    },
    {
      id: "3",
      name: "Zora",
      role: "Villain",
      style: "neon",
      thumbnail: "https://api.dicebear.com/7.x/avataaars/svg?seed=Zora",
      poses: 10,
      expressions: 5,
      status: "approved",
    },
    {
      id: "4",
      name: "Pip",
      role: "Sidekick",
      style: "simple",
      thumbnail: "https://api.dicebear.com/7.x/avataaars/svg?seed=Pip",
      poses: 3,
      expressions: 3,
      status: "draft",
    },
  ];

  const filtered = mockCharacters.filter((c) =>
    c.name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Character Library</h1>
          <p className="text-muted-foreground">
            Manage characters, poses, expressions, and style overrides
          </p>
        </div>
        <button className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow hover:bg-primary/90">
          <Plus className="h-3 w-3" /> Create Character
        </button>
      </div>

      <div className="flex gap-4">
        <div className="relative flex-1">
          <Image className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <input
            className="w-full rounded-md border pl-10 pr-4 py-2"
            placeholder="Search characters..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setView("grid")}
            className={`p-2 rounded-md transition-colors ${
              view === "grid" ? "bg-primary text-primary-foreground" : "bg-secondary text-secondary-foreground"
            }`}
          >
            <Image className="h-4 w-4" />
          </button>
          <button
            onClick={() => setView("list")}
            className={`p-2 rounded-md transition-colors ${
              view === "list" ? "bg-primary text-primary-foreground" : "bg-secondary text-secondary-foreground"
            }`}
          >
            <UserRound className="h-4 w-4" />
          </button>
        </div>
      </div>

      {view === "grid" ? (
        <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-4">
          {filtered.map((char) => (
            <CharacterCard key={char.id} char={char} />
          ))}
          {filtered.length === 0 && (
            <div className="col-span-full rounded-xl border bg-card p-12 text-center">
              <p className="text-muted-foreground">No characters found</p>
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-xl border bg-card overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs font-semibold text-muted-foreground">
                <th className="pb-4 pl-6">Character</th>
                <th className="pb-4">Role</th>
                <th className="pb-4">Style</th>
                <th className="pb-4">Poses</th>
                <th className="pb-4">Expressions</th>
                <th className="pb-4">Status</th>
                <th className="pb-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((char) => (
                <tr
                  key={char.id}
                  className="border-b hover:bg-accent/50 transition-colors"
                >
                  <td className="py-4 pl-6">
                    <div className="flex items-center gap-3">
                      <img
                        src={char.thumbnail}
                        alt={char.name}
                        className="h-10 w-10 rounded-full object-cover"
                      />
                      <div>
                        <p className="font-medium">{char.name}</p>
                        <p className="text-xs text-muted-foreground">{char.style}</p>
                      </div>
                    </div>
                  </td>
                  <td className="py-4">{char.role}</td>
                  <td className="py-4">
                    <span className="text-xs text-muted-foreground capitalize">
                      {char.style}
                    </span>
                  </td>
                  <td className="py-4">{char.poses}</td>
                  <td className="py-4">{char.expressions}</td>
                  <td className="py-4">
                    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium ${
                      char.status === "approved"
                        ? "bg-green-100 text-green-700"
                        : char.status === "review"
                        ? "bg-yellow-100 text-yellow-700"
                        : "bg-slate-100 text-slate-700"
                    }`}>
                      {char.status}
                    </span>
                  </td>
                  <td className="py-4 text-right">
                    <div className="flex items-center gap-2">
                      <button className="text-sm text-muted-foreground hover:text-primary">Open</button>
                      <button className="text-sm text-muted-foreground hover:text-destructive">Delete</button>
                    </div>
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

interface CharacterCardProps {
  char: {
    id: string;
    name: string;
    role: string;
    style: string;
    thumbnail: string;
    poses: number;
    expressions: number;
    status: string;
  };
}

function CharacterCard({ char }: CharacterCardProps) {
  return (
    <div className="rounded-xl border p-4 hover:bg-accent transition-colors cursor-pointer group">
      <div className="relative aspect-square rounded-lg border overflow-hidden mb-3 group">
        <img
          src={char.thumbnail}
          alt={char.name}
          className="h-full w-full object-cover group-hover:scale-105 transition-transform duration-200"
        />
        <div className="absolute top-2 right-2">
          <span className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-xs font-bold ${
            char.status === "approved"
              ? "bg-green-500/90 text-white"
              : char.status === "review"
              ? "bg-yellow-500/90 text-white"
              : "bg-slate-500/90 text-white"
          }`}>
            {char.status.charAt(0).toUpperCase() + char.status.slice(1)}
          </span>
        </div>
      </div>
      <h3 className="text-sm font-medium">{char.name}</h3>
      <p className="text-xs text-muted-foreground">{char.role}</p>
      <div className="flex items-center justify-between mt-2 text-xs text-muted-foreground">
        <span>{char.poses} poses</span>
        <span>{char.expressions} expressions</span>
        <span className="capitalize">{char.style}</span>
      </div>
    </div>
  );
}
