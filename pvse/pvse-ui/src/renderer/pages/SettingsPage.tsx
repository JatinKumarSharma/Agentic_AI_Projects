import {
  Sun,
  Moon,
  Palette,
  Bell,
  User,
  Lock,
} from "lucide-react";
import { useThemeState } from "@/store/useStore";

export function SettingsPage() {
  const { theme, setTheme } = useThemeState();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Settings</h1>
        <p className="text-muted-foreground">
          Configure PVSE Studio preferences
        </p>
      </div>

      <div className="rounded-xl border bg-card p-6">
        <h2 className="text-lg font-semibold mb-6">Appearance</h2>
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-medium">Theme</h3>
              <p className="text-sm text-muted-foreground">
                Choose between light and dark mode
              </p>
            </div>
            <div className="flex items-center gap-4">
              <button
                onClick={() => setTheme("light")}
                className={`p-2 rounded-md transition-colors ${
                  theme === "light" ? "bg-primary text-primary-foreground shadow" : "bg-secondary text-secondary-foreground hover:bg-accent"
                }`}
                title="Light theme"
              >
                <Sun className="h-4 w-4" />
              </button>
              <button
                onClick={() => setTheme("dark")}
                className={`p-2 rounded-md transition-colors ${
                  theme === "dark" ? "bg-primary text-primary-foreground shadow" : "bg-secondary text-secondary-foreground hover:bg-accent"
                }`}
                title="Dark theme"
              >
                <Moon className="h-4 w-4" />
              </button>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <input
              id="use-system"
              type="checkbox"
              className="rounded border-primary"
              defaultChecked={false}
            />
            <label htmlFor="use-system" className="text-sm text-muted-foreground">
              Use system preference
            </label>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div className="p-4 rounded-lg border">
              <Palette className="h-5 w-5 mb-2" />
              <h4 className="font-medium">Accent Color</h4>
              <p className="text-xs text-muted-foreground">Customize UI accent color</p>
            </div>
            <div className="p-4 rounded-lg border">
              <span className="h-5 w-5 mb-2 text-muted-foreground">A</span>
              <h4 className="font-medium">UI Scale</h4>
              <p className="text-xs text-muted-foreground">Adjust interface density</p>
            </div>
          </div>
        </div>
      </div>

      <div className="rounded-xl border bg-card p-6">
        <h2 className="text-lg font-semibold mb-6">Notifications</h2>
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Bell className="h-4 w-4 text-muted-foreground" />
              <div>
                <h4 className="font-medium">Render Completion</h4>
                <p className="text-xs text-muted-foreground">
                  Notify when a render job completes
                </p>
              </div>
            </div>
            <input
              id="notify-render"
              type="checkbox"
              className="rounded border-primary"
              defaultChecked
            />
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Bell className="h-4 w-4 text-muted-foreground" />
              <div>
                <h4 className="font-medium">Approval Requests</h4>
                <p className="text-xs text-muted-foreground">
                  Notify when someone requests your approval
                </p>
              </div>
            </div>
            <input
              id="notify-approval"
              type="checkbox"
              className="rounded border-primary"
              defaultChecked
            />
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Bell className="h-4 w-4 text-muted-foreground" />
              <div>
                <h4 className="font-medium">System Updates</h4>
                <p className="text-xs text-muted-foreground">
                  Notify about PVSE Studio updates
                </p>
              </div>
            </div>
            <input
              id="notify-updates"
              type="checkbox"
              className="rounded border-primary"
              defaultChecked={false}
            />
          </div>
        </div>
      </div>

      <div className="rounded-xl border bg-card p-6">
        <h2 className="text-lg font-semibold mb-6">Storage & Cache</h2>
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-medium">Local Cache</h3>
              <p className="text-sm text-muted-foreground">
                Cached renders and previews
              </p>
            </div>
            <span className="text-sm text-muted-foreground">2.4 GB</span>
          </div>
          <button
            className="text-sm text-primary hover:text-primary/90 underline"
          >
            Clear Cache
          </button>
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-medium">Auto-save</h3>
              <p className="text-sm text-muted-foreground">
                Automatically save project changes
              </p>
            </div>
            <input
              id="auto-save"
              type="checkbox"
              className="rounded border-primary"
              defaultChecked
            />
          </div>
        </div>
      </div>

      <div className="rounded-xl border bg-card p-6">
        <h2 className="text-lg font-semibold mb-6">Account</h2>
        <div className="space-y-4">
          <div className="flex items-center gap-4">
            <User className="h-5 w-5 text-muted-foreground" />
            <div>
              <h3 className="font-medium">Solo Animator</h3>
              <p className="text-sm text-muted-foreground">Local installation</p>
            </div>
          </div>
          <div className="flex items-center gap-4">
            <Lock className="h-5 w-5 text-muted-foreground" />
            <div>
              <h3 className="font-medium">License</h3>
              <p className="text-sm text-muted-foreground">MIT License</p>
            </div>
          </div>
          <button
            className="w-full rounded-md border px-4 py-2 text-sm hover:bg-accent"
          >
            Sign Out
          </button>
        </div>
      </div>

      <div className="rounded-xl border bg-card p-6">
        <h2 className="text-lg font-semibold mb-6">About</h2>
        <div className="space-y-2">
          <p className="text-sm">PVSE Studio v1.0.0</p>
          <p className="text-sm text-muted-foreground">
            Programmatic Visual Storytelling Engine
          </p>
          <p className="text-sm text-muted-foreground">
            Built with React, TypeScript, and FastAPI
          </p>
          <button
            className="text-sm text-primary hover:text-primary/90 underline mt-2"
          >
            View License
          </button>
        </div>
      </div>
    </div>
  );
}
