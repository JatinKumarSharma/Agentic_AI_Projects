import { Boxes, Building2, Clapperboard, Settings, X } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useLanguage } from '../../i18n/LanguageContext';

const navItems = [
  { href: '/', labelKey: 'nav.produce', icon: Clapperboard },
  { href: '/build3d', labelKey: 'nav.build3d', icon: Building2 },
  { href: '/runs', labelKey: 'nav.runs', icon: Clapperboard },
  { href: '/studio3d', labelKey: 'nav.studio3d', icon: Boxes },
  { href: '/settings', labelKey: 'nav.settings', icon: Settings },
];

const stepKeys = ['shell.step1', 'shell.step2', 'shell.step3'];

export function Sidebar({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { t } = useLanguage();

  return (
    <aside
      className={`fixed inset-y-0 left-0 z-30 w-64 border-r bg-card/80 backdrop-blur transition-transform duration-300 ease-in-out md:translate-x-0 ${
        isOpen ? 'translate-x-0' : '-translate-x-full'
      }`}
    >
      <div className="flex h-full flex-col">
        <div className="flex h-16 items-center justify-between border-b px-4">
          <div className="flex items-center gap-2.5">
            <img src="/icon.svg" alt="" className="h-7 w-7 rounded-md" />
            <span className="font-display text-base font-semibold tracking-tight">PVSE Studio</span>
          </div>
          <button
            onClick={onClose}
            className="rounded-md p-2 text-muted-foreground hover:bg-accent hover:text-accent-foreground md:hidden"
            aria-label="Close sidebar"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 p-3" aria-label="Main">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === '/'
                ? pathname === '/' || pathname.startsWith('/production')
                : item.href === '/settings'
                  ? ['/settings', '/models'].some((base) => pathname === base || pathname.startsWith(`${base}/`))
                  : pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <button
                key={item.href}
                onClick={() => {
                  navigate(item.href);
                  onClose();
                }}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  active
                    ? 'bg-primary/10 text-primary'
                    : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{t(item.labelKey)}</span>
                {active && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-primary" aria-hidden="true" />}
              </button>
            );
          })}
        </nav>

        <div className="space-y-3 border-t p-4">
          <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">{t('shell.how')}</p>
          <ol className="space-y-2">
            {stepKeys.map((stepKey, index) => (
              <li key={stepKey} className="flex gap-2 text-xs text-muted-foreground">
                <span className="font-mono text-primary">{index + 1}.</span>
                <span>{t(stepKey)}</span>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </aside>
  );
}
