# PVSE Studio - Desktop Application

A downloadable, local-first visual storytelling studio built on the PVSE engine.

## Features

- **Project Management** - Create, organize, and manage animation projects
- **Asset Library** - Upload, version, and tag characters, environments, props
- **Scene Editor** - Canvas-based visual editor with drag-and-drop layers
- **Animation Timeline** - Keyframe-based animation editor with easing controls
- **Character Library** - Character poses, expressions, and style overrides
- **Render Queue** - Monitor and manage render jobs with progress tracking
- **Approvals** - Human-in-the-loop approval workflow
- **Themes** - Light and dark mode support

## Tech Stack

- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS
- **Desktop**: Electron
- **Backend**: Python FastAPI (embedded)
- **Renderer**: Remotion (for video rendering)

## Development

```bash
# Install dependencies
npm install

# Run in development mode (Vite + Electron)
npm run electron-dev

# Build for production
npm run build

# Type check
npm run type-check
```

## Project Structure

```
src/
├── main/           # Electron main process
├── preload/        # Preload scripts (bridge to renderer)
└── renderer/       # React frontend
    ├── App.tsx     # App entry with routing
    ├── main.tsx    # React DOM entry
    ├── components/ # UI components
    ├── pages/      # Page components
    ├── store/      # Zustand state management
    ├── services/   # API service layer
    ├── theme/      # Theme context
    ├── types/      # TypeScript types
    └── index.css   # Tailwind styles
```

## License

MIT