import { useEffect, useState, type ReactNode } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Bell,
  ChevronDown,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  ShieldCheck,
  X,
} from 'lucide-react';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/shared/DropdownMenu';
import { SearchField } from '@/components/shared/SearchField';
import { Tooltip } from '@/components/shared/Tooltip';
import { NAV_GROUPS, getNavItemByPath } from '@/app/navigation';
import { cn } from '@/lib/utils';
import type { FinancialYearId, User } from '@/types/financial';

interface AppShellProps {
  user: User;
  financialYear: FinancialYearId;
  onFinancialYearChange: (fy: FinancialYearId) => void;
  children: ReactNode;
}

export function AppShell({
  user,
  financialYear,
  onFinancialYearChange,
  children,
}: AppShellProps) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [globalQuery, setGlobalQuery] = useState('');
  const location = useLocation();
  const navigate = useNavigate();

  const currentNav = getNavItemByPath(location.pathname);
  const currentTitle = currentNav?.label ?? 'Overview';

  useEffect(() => {
    document.title = `${currentTitle} | Fiscally`;
  }, [currentTitle]);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  const renderNavContent = (isCompact: boolean) => (
    <div className="flex h-full flex-col">
      <div
        className={cn(
          'flex h-14 items-center border-b border-border px-3',
          isCompact ? 'justify-center' : 'justify-between px-4',
        )}
      >
        <Link
          to="/overview"
          className="flex items-center gap-2.5 text-text-primary no-underline"
          aria-label="Fiscally Home"
        >
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-accent text-xs font-semibold text-white">
            F
          </div>
          {!isCompact && (
            <div className="leading-none">
              <span className="block text-sm font-semibold tracking-tight text-text-primary">
                Fiscally
              </span>
              <span className="block text-[10px] font-medium text-text-secondary">
                Financial Twin
              </span>
            </div>
          )}
        </Link>
        {!isCompact && (
          <button
            type="button"
            onClick={() => setCollapsed(true)}
            aria-label="Collapse sidebar"
            className="hidden rounded-md p-1 text-text-secondary hover:bg-surface-subtle hover:text-text-primary lg:inline-flex"
          >
            <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
      </div>

      <nav aria-label="Primary" className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            {!isCompact && (
              <p className="mb-1.5 px-2.5 text-[11px] font-semibold tracking-wider text-text-secondary/80">
                {group.label}
              </p>
            )}
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const linkNode = (
                  <NavLink
                    to={item.path}
                    className={({ isActive }) =>
                      cn(
                        'group relative flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm font-medium transition-colors',
                        isCompact && 'justify-center px-0',
                        isActive
                          ? 'bg-accent-subtle text-accent'
                          : 'text-text-secondary hover:bg-surface-subtle hover:text-text-primary',
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && (
                          <span
                            aria-hidden="true"
                            className="absolute left-0 top-1.5 bottom-1.5 w-0.5 rounded-r bg-accent"
                          />
                        )}
                        <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                        {!isCompact && <span className="truncate">{item.label}</span>}
                      </>
                    )}
                  </NavLink>
                );

                return (
                  <li key={item.path}>
                    {isCompact ? (
                      <Tooltip content={item.label} side="right">
                        {linkNode}
                      </Tooltip>
                    ) : (
                      linkNode
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className="border-t border-border p-2.5">
        {isCompact ? (
          <button
            type="button"
            onClick={() => setCollapsed(false)}
            aria-label="Expand sidebar"
            className="flex w-full items-center justify-center rounded-md p-2 text-text-secondary hover:bg-surface-subtle hover:text-text-primary"
          >
            <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
          </button>
        ) : (
          <div className="flex items-center gap-2 rounded-md bg-bg px-2.5 py-2 text-[11px] text-text-secondary">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
            <span className="truncate">Synthetic Sandbox · Stage 1</span>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-bg text-text-primary">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      {/* Desktop Sidebar */}
      <aside
        aria-label="Sidebar navigation"
        className={cn(
          'fixed inset-y-0 left-0 z-30 hidden border-r border-border bg-surface transition-[width] duration-150 print:hidden lg:block',
          collapsed ? 'w-[64px]' : 'w-[240px]',
        )}
      >
        {renderNavContent(collapsed)}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation menu">
          <div
            className="fixed inset-0 bg-text-primary/35"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="fixed inset-y-0 left-0 z-50 w-[260px] border-r border-border bg-surface shadow-md">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation menu"
              className="absolute right-3 top-3.5 rounded-md p-1 text-text-secondary hover:bg-surface-subtle hover:text-text-primary"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
            {renderNavContent(false)}
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div
        className={cn(
          'flex min-h-screen flex-col transition-[padding-left] duration-150',
          collapsed ? 'lg:pl-[64px]' : 'lg:pl-[240px]',
        )}
      >
        {/* Top Navigation Bar */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-border bg-surface px-4 print:hidden sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-border text-text-secondary hover:bg-surface-subtle hover:text-text-primary lg:hidden"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>
            <div className="flex min-w-0 items-center gap-2 text-sm">
              <span className="hidden text-text-secondary sm:inline">Fiscally</span>
              <span className="hidden text-border-strong sm:inline" aria-hidden="true">
                /
              </span>
              <span className="truncate font-semibold text-text-primary">{currentTitle}</span>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <SearchField
              value={globalQuery}
              onChange={setGlobalQuery}
              placeholder="Search pages or records..."
              ariaLabel="Global search"
              className="hidden w-56 md:flex lg:w-64"
            />

            <label htmlFor="fy-selector" className="visually-hidden">
              Financial year
            </label>
            <select
              id="fy-selector"
              value={financialYear}
              onChange={(e) => onFinancialYearChange(e.target.value as FinancialYearId)}
              className="h-9 rounded-md border border-border bg-surface px-2.5 text-xs font-medium text-text-primary shadow-xs focus:border-accent focus:outline-none"
            >
              <option value="FY2026-27">FY 2026-27 (INR)</option>
              <option value="FY2025-26">FY 2025-26 (INR)</option>
            </select>

            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button
                  type="button"
                  aria-label="Notifications"
                  className="relative inline-flex h-9 w-9 items-center justify-center rounded-md border border-border bg-surface text-text-secondary hover:bg-surface-subtle hover:text-text-primary"
                >
                  <Bell className="h-4 w-4" aria-hidden="true" />
                  <span
                    aria-hidden="true"
                    className="absolute right-2 top-2 h-1.5 w-1.5 rounded-full bg-warning"
                  />
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent className="w-72">
                <div className="px-2.5 py-1.5 text-xs font-semibold text-text-primary">
                  Priority Alerts (3)
                </div>
                <DropdownMenuSeparator />
                <DropdownMenuItem onSelect={() => navigate('/tax-centre')}>
                  <span>Tax reserve ₹45,000 below Q4 target</span>
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => navigate('/transactions')}>
                  <span>3 transactions need category review</span>
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => navigate('/documents')}>
                  <span>Missing Q3 Form 16A certificate</span>
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>

            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button
                  type="button"
                  className="inline-flex h-9 items-center gap-2 rounded-md border border-border bg-surface px-2.5 text-xs font-medium text-text-primary hover:bg-surface-subtle"
                >
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-accent-subtle text-[11px] font-semibold text-accent">
                    {user.preferredName.slice(0, 1)}
                  </span>
                  <span className="hidden sm:inline">{user.name}</span>
                  <ChevronDown className="h-3.5 w-3.5 text-text-secondary" aria-hidden="true" />
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent>
                <div className="px-2.5 py-1.5">
                  <p className="text-xs font-semibold text-text-primary">{user.name}</p>
                  <p className="text-[11px] text-text-secondary">{user.email}</p>
                </div>
                <DropdownMenuSeparator />
                <DropdownMenuItem onSelect={() => navigate('/settings')}>
                  <Settings className="h-3.5 w-3.5 text-text-secondary" aria-hidden="true" />
                  <span>Settings</span>
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => navigate('/overview')}>
                  <span>Simulated Session</span>
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="mx-auto w-full max-w-[1360px] flex-1 px-4 py-6 sm:px-6">
          {children}
        </main>
      </div>
    </div>
  );
}
