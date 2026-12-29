import {
  Menu,
  Sun,
  Moon,
  Clapperboard,
} from "lucide-react";
import { useThemeState } from "@/store/useStore";

interface TopBarProps {
  onMenuToggle: () => void;
}

export function TopBar({ onMenuToggle }: TopBarProps) {
  const { theme, toggleTheme } = useThemeState();

  return (
    <header className="h-16 border-b bg-background/95 backdrop-blur supports-[backdrop-blur]:bg-background/80 sticky top-0 z-20">
      <div className="flex h-full w-full items-center justify-between px-4">
        <div className="flex items-center gap-4">
          <button
            onClick={onMenuToggle}
            className="mr-2 inline-flex items-center justify-center rounded-md p-2 text-muted-foreground hover:bg-accent hover:text-accent-foreground"
            aria-label="Toggle sidebar"
          >
            <Menu className="h-4 w-4" />
          </button>
          <div className="flex items-center gap-2">
            <div className="h-6 w-6 rounded bg-primary p-0.5">
              <Clapperboard className="h-4 w-4 text-primary-foreground" />
            </div>
            <span className="text-sm font-semibold tracking-tight">PVSE Studio</span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={toggleTheme}
            className="inline-flex items-center justify-center rounded-md p-2 text-muted-foreground hover:bg-accent hover:text-accent-foreground"
            aria-label="Toggle theme"
          >
            {theme === "dark" ? (
              <Sun className="h-4 w-4" />
            ) : (
              <Moon className="h-4 w-4" />
            )}
          </button>
        </div>
      </div>
    </header>
  );
}
