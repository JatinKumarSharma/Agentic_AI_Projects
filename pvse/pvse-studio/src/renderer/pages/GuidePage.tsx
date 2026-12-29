import { Link, useLocation } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';

export default function GuidePage() {
  const { hash } = useLocation();
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-semibold tracking-tight">Setup guide</h1>
          <p className="text-sm text-muted-foreground">
            Minimum computer specs, local and API models, dense vs sparse, and the Kaggle GPU key.
          </p>
        </div>
        <Link
          to="/settings"
          className="inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium hover:border-primary/50"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Settings
        </Link>
      </div>
      <iframe
        title="PVSE Studio setup guide"
        src={`/setup-guide.html${hash}`}
        className="h-[78vh] w-full rounded-xl border bg-white"
      />
    </div>
  );
}
