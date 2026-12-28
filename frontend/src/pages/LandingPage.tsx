import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BadgeIndianRupee,
  Bot,
  BrainCircuit,
  CheckCircle2,
  FileSpreadsheet,
  Landmark,
  LineChart,
  ShieldCheck,
  Sparkles,
  Target,
  Wallet,
} from 'lucide-react';

const FEATURES = [
  {
    icon: Wallet,
    title: 'Financial Digital Twin',
    description:
      'See your accounts, assets, liabilities, and goals in one live view of your true net worth.',
  },
  {
    icon: FileSpreadsheet,
    title: 'Effortless data import',
    description:
      'Bring in statements, spreadsheets, and documents, then review clean extracted records before importing.',
  },
  {
    icon: LineChart,
    title: 'Forecasts that learn',
    description:
      'Explore cashflow and net-worth projections with transparent confidence ranges and trend signals.',
  },
  {
    icon: BadgeIndianRupee,
    title: 'Indian tax clarity',
    description:
      'Compare tax regimes, estimate liability, and keep reserves ready with a deterministic rule engine.',
  },
  {
    icon: Target,
    title: 'Actionable optimisation',
    description:
      'Get prioritised recommendations for debt payoff, emergency savings, and goal funding — then track outcomes.',
  },
  {
    icon: Bot,
    title: 'Grounded AI assistant',
    description:
      'Ask questions about your money and get answers traced to your real data, with approval before any action.',
  },
];

const STEPS = [
  {
    step: '01',
    title: 'Connect your finances',
    description: 'Add accounts, upload statements, or start manually. Your data stays isolated to your account.',
  },
  {
    step: '02',
    title: 'Understand your position',
    description: 'See your net worth, cashflow, risk profile, tax position, and forecasts in one place.',
  },
  {
    step: '03',
    title: 'Take confident action',
    description: 'Follow personalised recommendations, build action plans, and verify the results over time.',
  },
];

export function LandingPage() {
  return (
    <div className="min-h-screen overflow-x-hidden bg-bg text-text-primary">
      <header className="sticky top-0 z-30 border-b border-border/80 bg-bg/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
          <Link to="/" className="flex items-center gap-2.5" aria-label="Fiscally home">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-sm font-semibold text-white shadow-xs">
              F
            </span>
            <span className="text-base font-semibold tracking-tight">Fiscally</span>
          </Link>

          <nav className="hidden items-center gap-7 text-sm text-text-secondary md:flex" aria-label="Landing sections">
            <a className="transition-colors hover:text-text-primary" href="#features">
              Features
            </a>
            <a className="transition-colors hover:text-text-primary" href="#how-it-works">
              How it works
            </a>
            <a className="transition-colors hover:text-text-primary" href="#security">
              Security
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <Link
              to="/login"
              className="inline-flex h-9 items-center justify-center rounded-md px-3.5 text-sm font-medium text-text-primary transition-colors hover:bg-surface-subtle"
            >
              Log in
            </Link>
            <Link
              to="/register"
              className="inline-flex h-9 items-center justify-center rounded-md bg-accent px-3.5 text-sm font-medium text-white shadow-xs transition-colors hover:bg-accent-hover"
            >
              Sign up
            </Link>
          </div>
        </div>
      </header>

      <main>
        <section className="relative isolate overflow-hidden">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(60%_45%_at_18%_0%,rgba(23,107,91,0.10)_0%,rgba(23,107,91,0)_70%),radial-gradient(45%_40%_at_95%_15%,rgba(23,107,91,0.08)_0%,rgba(23,107,91,0)_75%)]"
          />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 -z-10 opacity-[0.35] [background-image:linear-gradient(to_right,var(--color-border)_1px,transparent_1px),linear-gradient(to_bottom,var(--color-border)_1px,transparent_1px)] [background-size:44px_44px] [mask-image:linear-gradient(to_bottom,black,transparent_78%)]"
          />

          <div className="mx-auto grid max-w-6xl items-center gap-14 px-5 pb-20 pt-16 sm:px-8 lg:grid-cols-[1.05fr_0.95fr] lg:pb-28 lg:pt-24">
            <div className="max-w-2xl">
              <div className="inline-flex items-center gap-2 rounded-full border border-accent/20 bg-accent-subtle px-3 py-1 text-xs font-medium text-accent">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                Your personal financial digital twin
              </div>

              <h1 className="mt-6 text-4xl font-semibold leading-[1.08] tracking-tight text-text-primary sm:text-5xl lg:text-6xl">
                Clarity for every rupee you{' '}
                <span className="text-accent">earn, own, and owe.</span>
              </h1>

              <p className="mt-6 max-w-xl text-base leading-relaxed text-text-secondary sm:text-lg">
                Fiscally brings your accounts, spending, goals, taxes, and forecasts into one
                calm workspace — with grounded AI guidance that never invents your numbers.
              </p>

              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Link
                  to="/register"
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-md bg-accent px-5 text-sm font-medium text-white shadow-sm transition-colors hover:bg-accent-hover"
                >
                  Create your account
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <Link
                  to="/login"
                  className="inline-flex h-11 items-center justify-center rounded-md border border-border-strong bg-surface px-5 text-sm font-medium text-text-primary shadow-xs transition-colors hover:bg-surface-subtle"
                >
                  Sign in to Fiscally
                </Link>
              </div>

              <div className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-text-secondary">
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-accent" aria-hidden="true" />
                  Private by design
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-accent" aria-hidden="true" />
                  Deterministic financial calculations
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-accent" aria-hidden="true" />
                  Built for Indian personal finance
                </span>
              </div>
            </div>

            <div className="relative mx-auto w-full max-w-lg lg:max-w-none">
              <div className="relative rounded-2xl border border-border bg-surface p-4 shadow-md sm:p-5">
                <div className="flex items-center justify-between border-b border-border pb-4">
                  <div>
                    <p className="text-xs font-medium text-text-secondary">Total net worth</p>
                    <p className="mt-1 text-2xl font-semibold tracking-tight tabular-nums">
                      ₹18,42,500
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-positive-subtle px-2.5 py-1 text-xs font-medium text-positive">
                    <ArrowRight className="h-3 w-3 -rotate-45" aria-hidden="true" />
                    +6.4% this quarter
                  </span>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-3">
                  <div className="rounded-lg border border-border bg-bg p-3">
                    <p className="text-xs text-text-secondary">Monthly surplus</p>
                    <p className="mt-1.5 text-lg font-semibold tabular-nums">₹34,200</p>
                    <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-border">
                      <div className="h-full w-[72%] rounded-full bg-accent" />
                    </div>
                  </div>
                  <div className="rounded-lg border border-border bg-bg p-3">
                    <p className="text-xs text-text-secondary">Savings rate</p>
                    <p className="mt-1.5 text-lg font-semibold tabular-nums">31.8%</p>
                    <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-border">
                      <div className="h-full w-[64%] rounded-full bg-positive" />
                    </div>
                  </div>
                </div>

                <div className="mt-4 rounded-lg border border-border bg-bg p-4">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-medium text-text-primary">Cashflow trend</p>
                    <span className="text-[11px] text-text-secondary">Last 6 months</span>
                  </div>
                  <div className="mt-4 flex h-24 items-end gap-2.5">
                    {[42, 58, 50, 70, 64, 82].map((height, index) => (
                      <div key={index} className="flex flex-1 flex-col justify-end gap-1">
                        <div
                          className="rounded-sm bg-accent/25"
                          style={{ height: `${Math.max(18, height - 18)}%` }}
                        />
                        <div
                          className="rounded-sm bg-accent"
                          style={{ height: `${height}%` }}
                        />
                      </div>
                    ))}
                  </div>
                </div>

                <div className="mt-4 flex items-start gap-3 rounded-lg border border-accent/20 bg-accent-subtle p-3.5">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-surface text-accent shadow-xs">
                    <BrainCircuit className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <div>
                    <p className="text-xs font-semibold text-text-primary">Fiscally insight</p>
                    <p className="mt-0.5 text-xs leading-relaxed text-text-secondary">
                      Your emergency fund covers 4.2 months. Redirecting ₹5,000 monthly could
                      reach your 6-month target 7 months sooner.
                    </p>
                  </div>
                </div>
              </div>

              <div className="absolute -bottom-5 -left-4 hidden items-center gap-2.5 rounded-xl border border-border bg-surface px-3.5 py-3 shadow-md sm:flex">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-positive-subtle text-positive">
                  <Landmark className="h-4 w-4" aria-hidden="true" />
                </span>
                <div>
                  <p className="text-[11px] text-text-secondary">Tax regime comparison</p>
                  <p className="text-xs font-semibold">New regime saves ₹18,400</p>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section id="features" className="border-y border-border bg-surface/70 py-20 sm:py-24">
          <div className="mx-auto max-w-6xl px-5 sm:px-8">
            <div className="max-w-2xl">
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent">
                Everything in one place
              </p>
              <h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">
                A clearer picture of your financial life.
              </h2>
              <p className="mt-4 text-base leading-relaxed text-text-secondary">
                From everyday spending to long-term planning, Fiscally connects the dots without
                replacing sound financial judgement with guesswork.
              </p>
            </div>

            <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {FEATURES.map((feature) => (
                <article
                  key={feature.title}
                  className="rounded-xl border border-border bg-surface p-5 shadow-xs transition-shadow hover:shadow-sm"
                >
                  <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-accent-subtle text-accent">
                    <feature.icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <h3 className="mt-4 text-sm font-semibold text-text-primary">{feature.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-text-secondary">
                    {feature.description}
                  </p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section id="how-it-works" className="py-20 sm:py-24">
          <div className="mx-auto max-w-6xl px-5 sm:px-8">
            <div className="grid gap-12 lg:grid-cols-[0.8fr_1.2fr] lg:items-start">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent">
                  How it works
                </p>
                <h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">
                  From scattered statements to a plan you can follow.
                </h2>
                <p className="mt-4 text-base leading-relaxed text-text-secondary">
                  Start in minutes and build a progressively richer view as you add more of your
                  financial life.
                </p>
              </div>

              <ol className="space-y-4">
                {STEPS.map((item) => (
                  <li
                    key={item.step}
                    className="flex gap-4 rounded-xl border border-border bg-surface p-5 shadow-xs"
                  >
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-accent text-xs font-semibold text-white">
                      {item.step}
                    </span>
                    <div>
                      <h3 className="text-sm font-semibold">{item.title}</h3>
                      <p className="mt-1.5 text-sm leading-relaxed text-text-secondary">
                        {item.description}
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </section>

        <section id="security" className="pb-20 sm:pb-24">
          <div className="mx-auto max-w-6xl px-5 sm:px-8">
            <div className="overflow-hidden rounded-2xl border border-accent/20 bg-accent px-6 py-10 text-white shadow-md sm:px-10 sm:py-12">
              <div className="grid items-center gap-8 lg:grid-cols-[1.2fr_0.8fr]">
                <div>
                  <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-white/90">
                    <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    Built with privacy and control at the core
                  </div>
                  <h2 className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">
                    Your money. Your data. Your decisions.
                  </h2>
                  <p className="mt-4 max-w-2xl text-sm leading-relaxed text-white/80 sm:text-base">
                    Every account is isolated, every calculation is explainable, and the assistant
                    asks for your approval before creating any action plan.
                  </p>
                </div>

                <div className="flex flex-col gap-3 sm:flex-row lg:flex-col lg:items-stretch">
                  <Link
                    to="/register"
                    className="inline-flex h-11 items-center justify-center gap-2 rounded-md bg-white px-5 text-sm font-semibold text-accent shadow-xs transition-opacity hover:opacity-90"
                  >
                    Get started free
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                  <Link
                    to="/login"
                    className="inline-flex h-11 items-center justify-center rounded-md border border-white/25 bg-white/10 px-5 text-sm font-medium text-white transition-colors hover:bg-white/15"
                  >
                    Sign in
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-border bg-surface">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-5 py-6 text-xs text-text-secondary sm:flex-row sm:px-8">
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-accent text-[10px] font-semibold text-white">
              F
            </span>
            <span>Fiscally — Personal Financial Digital Twin</span>
          </div>
          <div className="flex items-center gap-5">
            <Link to="/login" className="transition-colors hover:text-text-primary">
              Log in
            </Link>
            <Link to="/register" className="transition-colors hover:text-text-primary">
              Sign up
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
