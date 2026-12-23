import {
  Activity,
  ArrowLeftRight,
  BarChart3,
  Bot,
  CheckSquare,
  Database,
  FileBarChart2,
  FileText,
  Landmark,
  LayoutDashboard,
  PenTool,
  Settings,
  SlidersHorizontal,
  TrendingUp,
  type LucideIcon,
} from 'lucide-react';

export interface NavItem {
  label: string;
  path: string;
  icon: LucideIcon;
  checkpoint: 'A' | 'B' | 'C' | 'D' | 'E';
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    label: 'WORKSPACE',
    items: [
      { label: 'Overview', path: '/overview', icon: LayoutDashboard, checkpoint: 'A' },
      { label: 'Transactions', path: '/transactions', icon: ArrowLeftRight, checkpoint: 'B' },
      { label: 'Income & Expenses', path: '/income-expenses', icon: BarChart3, checkpoint: 'B' },
      { label: 'Financial Twin', path: '/financial-twin', icon: Activity, checkpoint: 'B' },
    ],
  },
  {
    label: 'INTELLIGENCE',
    items: [
      { label: 'Forecasts', path: '/forecasts', icon: TrendingUp, checkpoint: 'C' },
      { label: 'Tax Centre', path: '/tax-centre', icon: Landmark, checkpoint: 'C' },
      { label: 'Scenario Lab', path: '/scenario-lab', icon: SlidersHorizontal, checkpoint: 'C' },
      { label: 'Action Centre', path: '/action-centre', icon: CheckSquare, checkpoint: 'C' },
    ],
  },
  {
    label: 'AI WORKSPACE',
    items: [
      { label: 'AI Assistant', path: '/ai-assistant', icon: Bot, checkpoint: 'D' },
      { label: 'Reports', path: '/reports', icon: FileBarChart2, checkpoint: 'D' },
      { label: 'Content Studio', path: '/content-studio', icon: PenTool, checkpoint: 'D' },
    ],
  },
  {
    label: 'MANAGEMENT',
    items: [
      { label: 'Documents', path: '/documents', icon: FileText, checkpoint: 'E' },
      { label: 'Data Sources', path: '/data-sources', icon: Database, checkpoint: 'E' },
      { label: 'Settings', path: '/settings', icon: Settings, checkpoint: 'E' },
    ],
  },
];

export const ALL_NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items);

export function getNavItemByPath(pathname: string): NavItem | undefined {
  return ALL_NAV_ITEMS.find((item) => pathname === item.path || pathname.startsWith(`${item.path}/`));
}
