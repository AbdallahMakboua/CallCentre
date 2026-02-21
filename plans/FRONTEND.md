# AI-Powered IT ServiceDesk SaaS — Frontend Architecture

> Version 1.0 | UI/UX Design System & Component Breakdown | Pre-Implementation

---

## Table of Contents

1. [Frontend Philosophy](#1-frontend-philosophy)
2. [Technology Stack](#2-technology-stack)
3. [Design System](#3-design-system)
4. [Application Shell](#4-application-shell)
5. [Page Breakdown](#5-page-breakdown)
6. [Component Library](#6-component-library)
7. [State Management](#7-state-management)
8. [API Integration](#8-api-integration)
9. [Real-Time Features](#9-real-time-features)
10. [Responsive Design Strategy](#10-responsive-design-strategy)
11. [Performance Optimization](#11-performance-optimization)
12. [Accessibility](#12-accessibility)

---

## 1. Frontend Philosophy

| Principle | Implementation |
|---|---|
| **SaaS-Grade UI** | Clean, professional design inspired by Linear, Intercom, and Zendesk. No template look. |
| **Component-Driven** | Every UI element is a reusable component. Storybook-documented. |
| **Type-Safe** | Full TypeScript with strict mode. No `any` types. |
| **API-First** | Frontend consumes the REST API. No server-side rendering needed. |
| **Optimistic UI** | Mutations update the UI immediately, roll back on error. Feels instant. |
| **Mobile-First Responsive** | Designed for mobile breakpoints first, then scaled up. |
| **Accessible by Default** | WCAG 2.1 AA compliance. Semantic HTML, ARIA labels, keyboard navigation. |

---

## 2. Technology Stack

| Technology | Version | Purpose | Justification |
|---|---|---|---|
| **React** | 18+ | UI library | Industry standard, largest ecosystem, concurrent features |
| **TypeScript** | 5+ | Type safety | Catches bugs at compile time, better DX, self-documenting |
| **Vite** | 5+ | Build tool | Fast HMR, ESM-native, superior DX over CRA/Webpack |
| **TailwindCSS** | 3+ | Utility-first CSS | Rapid prototyping, consistent design, small bundle with purge |
| **Zustand** | 4+ | State management | Lightweight, no boilerplate, TypeScript-native, no providers |
| **React Router** | 6+ | Routing | Standard for React SPAs, data loaders, nested routes |
| **TanStack Query** | 5+ | Server state | Caching, background refetch, optimistic updates, devtools |
| **Recharts** | 2+ | Charts | Built on D3, React-native, responsive, accessible |
| **React Hook Form** | 7+ | Forms | Minimal re-renders, Zod validation, uncontrolled inputs |
| **Zod** | 3+ | Validation | Runtime type checking, shared with API schemas |
| **Headless UI** | 2+ | Accessible primitives | Unstyled, accessible dropdowns, modals, menus from Tailwind team |
| **Lucide React** | Latest | Icons | Clean, consistent icon set, tree-shakeable |
| **date-fns** | 3+ | Date formatting | Tree-shakeable, immutable, comprehensive date utilities |

---

## 3. Design System

### 3.1 Color Palette

```
Primary Brand:
├── primary-50:  #EFF6FF   (lightest background)
├── primary-100: #DBEAFE
├── primary-200: #BFDBFE
├── primary-300: #93C5FD
├── primary-400: #60A5FA
├── primary-500: #3B82F6   (main brand blue)
├── primary-600: #2563EB   (hover state)
├── primary-700: #1D4ED8   (active state)
├── primary-800: #1E40AF
├── primary-900: #1E3A8A   (darkest)

Neutral / Gray:
├── gray-50:  #F9FAFB   (page background)
├── gray-100: #F3F4F6   (card background)
├── gray-200: #E5E7EB   (borders)
├── gray-300: #D1D5DB   (disabled)
├── gray-400: #9CA3AF   (placeholder text)
├── gray-500: #6B7280   (secondary text)
├── gray-600: #4B5563   (body text)
├── gray-700: #374151   (headings)
├── gray-800: #1F2937   (sidebar bg in dark mode)
├── gray-900: #111827   (primary text)

Semantic Colors:
├── success:  #10B981   (green - resolved, success)
├── warning:  #F59E0B   (amber - SLA warning, pending)
├── error:    #EF4444   (red - breached, critical, error)
├── info:     #3B82F6   (blue - informational)

Status Colors:
├── new:              #8B5CF6  (purple)
├── ai_processing:    #6366F1  (indigo)
├── ai_resolved:      #10B981  (green)
├── escalated:        #F59E0B  (amber)
├── assigned:         #3B82F6  (blue)
├── in_progress:      #0EA5E9  (sky)
├── waiting_customer: #F97316  (orange)
├── resolved:         #10B981  (green)
├── closed:           #6B7280  (gray)
├── reopened:         #EF4444  (red)

Priority Colors:
├── low:      #10B981  (green)
├── medium:   #F59E0B  (amber)
├── high:     #F97316  (orange)
├── critical: #EF4444  (red)
```

### 3.2 Typography

```
Font Family:
├── Sans: Inter (primary) — clean, modern, excellent readability
├── Mono: JetBrains Mono (code blocks, ticket numbers)

Type Scale (rem):
├── xs:   0.75rem  / 12px  — labels, metadata
├── sm:   0.875rem / 14px  — secondary text, table cells
├── base: 1rem     / 16px  — body text, form inputs
├── lg:   1.125rem / 18px  — section headers
├── xl:   1.25rem  / 20px  — page subtitles
├── 2xl:  1.5rem   / 24px  — page titles
├── 3xl:  1.875rem / 30px  — dashboard metrics

Font Weights:
├── normal: 400 — body text
├── medium: 500 — labels, table headers
├── semibold: 600 — card titles, nav items
├── bold: 700 — page titles, metrics
```

### 3.3 Spacing Scale

```
Tailwind default scale (rem):
├── 1:  0.25rem  / 4px
├── 2:  0.5rem   / 8px
├── 3:  0.75rem  / 12px
├── 4:  1rem     / 16px
├── 5:  1.25rem  / 20px
├── 6:  1.5rem   / 24px
├── 8:  2rem     / 32px
├── 10: 2.5rem   / 40px
├── 12: 3rem     / 48px
├── 16: 4rem     / 64px

Component Spacing Standards:
├── Card padding: p-6 (24px)
├── Section gap: gap-6 (24px)
├── Form field gap: gap-4 (16px)
├── Button padding: px-4 py-2 (16px / 8px)
├── Table cell padding: px-4 py-3 (16px / 12px)
├── Page margin: px-6 py-6 (24px)
```

### 3.4 Border Radius

```
├── sm:   0.25rem / 4px   — badges, tags
├── md:   0.375rem / 6px  — buttons, inputs
├── lg:   0.5rem  / 8px   — cards, modals
├── xl:   0.75rem / 12px  — larger cards
├── full: 9999px           — avatars, dots
```

### 3.5 Shadows

```
├── sm:   0 1px 2px rgba(0,0,0,0.05)              — subtle lift
├── md:   0 4px 6px -1px rgba(0,0,0,0.1)          — cards
├── lg:   0 10px 15px -3px rgba(0,0,0,0.1)        — dropdowns, modals
├── xl:   0 20px 25px -5px rgba(0,0,0,0.1)        — elevated modals
```

### 3.6 Dark Mode

Supported via TailwindCSS `dark:` variant. Toggled via user preference stored in localStorage and synced with tenant settings.

```
Dark Mode Mappings:
├── Page background:  gray-50  → gray-900
├── Card background:  white    → gray-800
├── Primary text:     gray-900 → gray-100
├── Secondary text:   gray-500 → gray-400
├── Borders:          gray-200 → gray-700
├── Sidebar:          white    → gray-900
```

---

## 4. Application Shell

### 4.1 Layout Structure

```
┌──────────────────────────────────────────────────────┐
│  Top Bar (h-16)                                       │
│  ┌──────────┬───────────────────────┬───────────────┐│
│  │ Logo     │ Search Bar            │ Notif │Avatar ││
│  └──────────┴───────────────────────┴───────────────┘│
├───────────┬──────────────────────────────────────────┤
│ Sidebar   │  Main Content Area                       │
│ (w-64)    │                                          │
│           │  ┌────────────────────────────────────┐  │
│ Dashboard │  │  Page Header                       │  │
│ Tickets   │  │  ┌──────────┐ ┌──────────┐        │  │
│ KB        │  │  │Breadcrumb│ │ Actions  │        │  │
│ AI Chat   │  │  └──────────┘ └──────────┘        │  │
│ Reports   │  ├────────────────────────────────────┤  │
│ Settings  │  │                                    │  │
│           │  │  Page Content                      │  │
│ ───────── │  │                                    │  │
│ Admin     │  │  (varies per route)                │  │
│ Users     │  │                                    │  │
│ Billing   │  │                                    │  │
│ SLA       │  │                                    │  │
│           │  │                                    │  │
│           │  └────────────────────────────────────┘  │
└───────────┴──────────────────────────────────────────┘
```

### 4.2 Sidebar Navigation

```
Navigation Structure:

MAIN
├── 📊 Dashboard          /dashboard
├── 🎫 Tickets            /tickets
│   ├── All Tickets       /tickets
│   ├── My Tickets        /tickets?assigned=me
│   └── Unassigned        /tickets?assigned=none
├── 🤖 AI Chat            /ai/chat
├── 📚 Knowledge Base     /kb
│   ├── Articles          /kb/articles
│   └── Categories        /kb/categories
├── 📈 Reports            /reports

ADMIN (admin role only)
├── 👥 Users              /admin/users
├── ⚙️ Settings           /admin/settings
├── 📋 SLA Policies       /admin/sla
├── 💳 Billing            /admin/billing
└── 📝 Audit Log          /admin/audit
```

### 4.3 Mobile Layout

On screens < 768px:
- Sidebar collapses to a hamburger menu overlay
- Top bar becomes compact with icon-only actions
- Tables become card-based list views
- Dashboard metrics stack vertically
- AI chat becomes full-screen

---

## 5. Page Breakdown

### 5.1 Authentication Pages

#### Login Page
```
Route: /login
Components: AuthLayout, LoginForm, SocialLoginButtons, ForgotPasswordLink
Features:
├── Email + password form
├── "Remember me" checkbox
├── Forgot password link
├── Tenant slug in URL or subdomain
├── Error handling with toast messages
└── Redirect to dashboard on success
```

#### Register Page
```
Route: /register
Components: AuthLayout, RegisterForm, PlanSelector
Features:
├── Company name, email, password, first/last name
├── Plan selection (Free highlighted as default)
├── Terms of service acceptance
├── Email verification instruction after submit
└── Auto-create tenant + admin user
```

#### Forgot Password Page
```
Route: /forgot-password
Components: AuthLayout, ForgotPasswordForm, SuccessMessage
Features:
├── Email input
├── Submit triggers password reset email
└── Success confirmation screen
```

### 5.2 Dashboard Page

```
Route: /dashboard
Roles: All authenticated users
Components: StatCards, TicketChart, SLAGauge, AIResolutionRate, RecentTickets
```

```
┌──────────────────────────────────────────────────────────┐
│  Dashboard                                     Today ▾   │
├──────────┬──────────┬──────────┬────────────────────────┤
│  Open    │  Critical│  Avg     │  SLA Compliance        │
│  Tickets │  Tickets │  Response│                        │
│  47      │  3       │  12 min  │  94.2%                 │
│  ↑12%    │  ↓25%    │  ↓8%    │  ↑2.1%                 │
├──────────┴──────────┴──────────┴────────────────────────┤
│                                                          │
│  ┌─────────────────────────┐ ┌─────────────────────────┐│
│  │  Ticket Volume          │ │  AI Resolution Rate     ││
│  │  (Line chart - 30 days) │ │  (Donut chart)          ││
│  │                         │ │                         ││
│  │  ~~~~~~~~~~~~           │ │    ╭───╮               ││
│  │  ~~~   ~~~~~~           │ │   ╱ 67% ╲              ││
│  │                         │ │   ╰─────╯              ││
│  └─────────────────────────┘ └─────────────────────────┘│
│                                                          │
│  ┌─────────────────────────┐ ┌─────────────────────────┐│
│  │  Tickets by Status      │ │  Recent Tickets         ││
│  │  (Stacked bar chart)    │ │  (Table - last 10)      ││
│  │                         │ │                         ││
│  │  ██████████████         │ │  #1234 VPN not working  ││
│  │  ████████               │ │  #1233 Password reset   ││
│  │  ██████                 │ │  #1232 Laptop request   ││
│  └─────────────────────────┘ └─────────────────────────┘│
└──────────────────────────────────────────────────────────┘
```

### 5.3 Ticket List Page

```
Route: /tickets
Roles: Agent sees all, Customer sees own
Components: TicketTable, FilterBar, SortDropdown, PaginationControls, QuickActions
```

```
┌──────────────────────────────────────────────────────────┐
│  Tickets                              + New Ticket       │
├──────────────────────────────────────────────────────────┤
│  [Search...          ] Status▾ Priority▾ Category▾ Agent▾│
├──────────────────────────────────────────────────────────┤
│ # │ Title              │ Status     │Priority│ Assigned │ │
│───┼────────────────────┼────────────┼────────┼──────────│ │
│1234│VPN not connecting │ ●In Progress│🔴High  │ J. Smith │ │
│1233│Password reset req │ ●AI Resolved│🟡Med   │ AI Agent │ │
│1232│New laptop request │ ●New       │🟢Low   │    —     │ │
│1231│Email not syncing  │ ●Escalated │🔴High  │    —     │ │
│1230│Software install   │ ●Closed    │🟡Med   │ A. Jones │ │
├──────────────────────────────────────────────────────────┤
│  Showing 1-25 of 47          ← 1 2 3 →                  │
└──────────────────────────────────────────────────────────┘
```

### 5.4 Ticket Detail Page

```
Route: /tickets/:id
Roles: Agent sees all fields, Customer sees own ticket
Components: TicketHeader, TicketMetadata, CommentThread, CommentForm, 
            TicketSidebar, HistoryTimeline, AttachmentList, AIConversation
```

```
┌────────────────────────────────────────┬─────────────────┐
│  ← Back   #1234 VPN not connecting     │  Ticket Details │
│  Created by John Doe · 2 hours ago     │                 │
├────────────────────────────────────────┤  Status:        │
│                                        │  [In Progress ▾]│
│  I cannot connect to the company VPN   │                 │
│  from my home office. I have tried     │  Priority:      │
│  restarting my computer and the VPN    │  [🔴 High    ▾] │
│  client but it still shows...          │                 │
│                                        │  Assigned To:   │
│  📎 screenshot.png (245 KB)            │  [J. Smith   ▾] │
│                                        │                 │
│  ─── Comments ──────────────────────   │  Category:      │
│                                        │  [Network    ▾] │
│  🤖 AI Agent · 2 hours ago             │                 │
│  I found a relevant KB article about   │  SLA:           │
│  VPN connectivity. Please try...       │  Response: ✅ Met│
│  Confidence: 0.68 — Escalated          │  Resolution: ⏳ │
│                                        │  Due: 4h 23m    │
│  👤 J. Smith · 1 hour ago              │                 │
│  @John Doe Could you check if your     │  Tags:          │
│  VPN client version is 4.2 or above?   │  [vpn] [remote] │
│                                        │                 │
│  ┌────────────────────────────────┐    │  ─── History ── │
│  │  Write a comment...            │    │  Status: New →  │
│  │                                │    │  In Progress    │
│  │                    [Internal ☐]│    │  Assigned to    │
│  │              [📎] [Send]       │    │  J. Smith       │
│  └────────────────────────────────┘    │                 │
└────────────────────────────────────────┴─────────────────┘
```

### 5.5 New Ticket Page

```
Route: /tickets/new
Roles: Customer, Agent
Components: TicketForm, DuplicateDetector, AIChatWidget, CategoryPicker
```

```
┌──────────────────────────────────────────────────────────┐
│  New Ticket                                              │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  Title *                                                 │
│  ┌──────────────────────────────────────────────────┐   │
│  │ VPN not connecting from home                      │   │
│  └──────────────────────────────────────────────────┘   │
│                                                          │
│  ⚠️ Similar tickets found:                               │
│  ┌──────────────────────────────────────────────────┐   │
│  │ #1198 VPN connection drops frequently (92% match) │   │
│  │ #1156 Cannot connect to VPN (89% match)           │   │
│  │ [View these tickets] or [Continue creating]       │   │
│  └──────────────────────────────────────────────────┘   │
│                                                          │
│  Description *                                           │
│  ┌──────────────────────────────────────────────────┐   │
│  │ (Markdown editor with preview toggle)             │   │
│  │                                                    │   │
│  └──────────────────────────────────────────────────┘   │
│                                                          │
│  Category         Priority                               │
│  [Network      ▾] [Medium    ▾]                          │
│                                                          │
│  Attachments                                             │
│  [📎 Drop files here or click to upload]                 │
│                                                          │
│  ┌──────────────────────────────────────────────────┐   │
│  │ 🤖 AI Assistant: I can help with VPN issues.      │   │
│  │ Would you like me to try resolving this first?    │   │
│  │                                                    │   │
│  │ [Yes, try AI first]  [No, create ticket directly] │   │
│  └──────────────────────────────────────────────────┘   │
│                                                          │
│                          [Cancel]  [Create Ticket]       │
└──────────────────────────────────────────────────────────┘
```

### 5.6 AI Chat Page

```
Route: /ai/chat OR embedded in ticket creation
Roles: Customer
Components: ChatWindow, ChatMessage, ChatInput, KBArticleCard, ConfidenceBadge
```

```
┌──────────────────────────────────────────────────────────┐
│  🤖 AI Assistant                          End Chat ×     │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  ┌──────────────────────────────────┐                   │
│  │ 🤖 Hi! I am the IT ServiceDesk   │                   │
│  │ AI assistant. How can I help you  │                   │
│  │ today?                            │                   │
│  └──────────────────────────────────┘                   │
│                                                          │
│                   ┌──────────────────────────────────┐   │
│                   │ 👤 I cannot connect to the VPN   │   │
│                   │ from my home office              │   │
│                   └──────────────────────────────────┘   │
│                                                          │
│  ┌──────────────────────────────────┐                   │
│  │ 🤖 I found some information that │                   │
│  │ might help with VPN issues.      │  ██░░ streaming   │
│  │                                   │                   │
│  │ 📄 Related: "VPN Troubleshooting │                   │
│  │   Guide" (95% match)             │                   │
│  │                                   │                   │
│  │ Step 1: Check your VPN client... │                   │
│  │ Step 2: Verify your credentials..│                   │
│  │                                   │                   │
│  │ Confidence: 0.82 ●●●●○           │                   │
│  └──────────────────────────────────┘                   │
│                                                          │
│  ┌──────────────────────────────────────────────────┐   │
│  │ Type your message...                  [Send →]    │   │
│  └──────────────────────────────────────────────────┘   │
│  [👍 Resolved] [👎 Not helpful - escalate to human]      │
└──────────────────────────────────────────────────────────┘
```

### 5.7 Knowledge Base Pages

#### Article List
```
Route: /kb/articles
Components: ArticleGrid, CategorySidebar, SearchBar, ArticleCard
```

#### Article Detail
```
Route: /kb/articles/:slug
Components: ArticleContent, ArticleMeta, HelpfulVote, RelatedArticles, TableOfContents
```

#### Article Editor (Agent/Admin)
```
Route: /kb/articles/new OR /kb/articles/:id/edit
Components: MarkdownEditor, PreviewPane, CategoryPicker, TagInput, PublishControls
```

### 5.8 Admin Pages

#### User Management
```
Route: /admin/users
Components: UserTable, InviteUserModal, EditUserDrawer, RoleSelector, StatusToggle
Features: Invite by email, change role, deactivate/reactivate, view activity
```

#### Billing Page
```
Route: /admin/billing
Components: PlanCard, UsageMeter, InvoiceTable, UpgradeModal, StripePortalButton
```

```
┌──────────────────────────────────────────────────────────┐
│  Billing                                                  │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  Current Plan: Pro ($49/mo)          [Manage in Stripe]  │
│  Next billing date: March 1, 2026                        │
│                                                          │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────────────┐│
│  │ Free        │ │ Pro ✓       │ │ Enterprise          ││
│  │ $0/mo       │ │ $49/mo      │ │ $199/mo             ││
│  │             │ │             │ │                     ││
│  │ 50 tickets  │ │ 1K tickets  │ │ Unlimited tickets   ││
│  │ 3 users     │ │ 25 users    │ │ Unlimited users     ││
│  │ 20 AI chats │ │ 500 AI chats│ │ Unlimited AI chats  ││
│  │ 20 KB docs  │ │ 500 KB docs │ │ Unlimited KB docs   ││
│  │             │ │             │ │ Custom roles        ││
│  │             │ │             │ │ API access          ││
│  │             │ │             │ │ Priority support    ││
│  │ [Downgrade] │ │ [Current]   │ │ [Upgrade]           ││
│  └─────────────┘ └─────────────┘ └─────────────────────┘│
│                                                          │
│  Usage This Period                                       │
│  Tickets:     234 / 1,000  ████████░░░░ 23%             │
│  AI Chats:    156 / 500    ██████░░░░░░ 31%             │
│  KB Articles: 45  / 500    ██░░░░░░░░░░ 9%              │
│  Storage:     1.2GB / 5GB  █████░░░░░░░ 24%             │
│  Users:       8   / 25     ██████░░░░░░ 32%             │
│                                                          │
│  Recent Invoices                                         │
│  ┌──────────┬────────┬────────┬───────────────────────┐ │
│  │ Date     │ Amount │ Status │ Download              │ │
│  │ Feb 2026 │ $49.00 │ ✅ Paid│ 📄 PDF                │ │
│  │ Jan 2026 │ $49.00 │ ✅ Paid│ 📄 PDF                │ │
│  └──────────┴────────┴────────┴───────────────────────┘ │
└──────────────────────────────────────────────────────────┘
```

#### Settings Page
```
Route: /admin/settings
Components: SettingsForm, BusinessHoursEditor, HolidayManager, LogoUploader
Sections: General, Business Hours, AI Configuration, Notifications, Custom Fields
```

#### SLA Policy Management
```
Route: /admin/sla
Components: SLAPolicyTable, SLAPolicyForm, PriorityBadge
```

#### Audit Log
```
Route: /admin/audit
Components: AuditLogTable, FilterBar, AuditDetailDrawer
Columns: Timestamp, User, Action, Resource, Details
```

### 5.9 Escalation Queue (Agent)

```
Route: /escalations
Components: EscalationCard, QueueList, AIContextPanel, PickUpButton
```

```
┌──────────────────────────────────────────────────────────┐
│  Escalation Queue (5 pending)                            │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  ┌────────────────────────────────────────────────────┐ │
│  │ 🔴 CRITICAL  ·  #1231 Email not syncing            │ │
│  │ Escalated 15 min ago  ·  SLA: 45 min remaining     │ │
│  │ Reason: Low confidence (0.42)                      │ │
│  │ AI Summary: Customer reports Outlook not syncing    │ │
│  │ after password change. AI suggested reconfiguring   │ │
│  │ but customer says it did not work.                  │ │
│  │                                     [Pick Up]      │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
│  ┌────────────────────────────────────────────────────┐ │
│  │ 🟡 MEDIUM  ·  #1229 Printer not found              │ │
│  │ Escalated 32 min ago  ·  SLA: 3h remaining         │ │
│  │ Reason: Customer requested human agent              │ │
│  │ AI Summary: Customer on Floor 3 cannot see the      │ │
│  │ network printer HP4500. AI guided through driver    │ │
│  │ reinstall but customer prefers human help.          │ │
│  │                                     [Pick Up]      │ │
│  └────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────┘
```

---

## 6. Component Library

### 6.1 Atomic Components (Primitives)

| Component | Props | Description |
|---|---|---|
| `Button` | variant: primary/secondary/ghost/danger, size: sm/md/lg, loading, disabled, icon | All clickable actions |
| `Input` | type, label, error, placeholder, disabled, prefix, suffix | Text input fields |
| `Textarea` | label, error, rows, maxLength, counter | Multi-line text input |
| `Select` | options, value, onChange, placeholder, searchable, multi | Dropdown selection |
| `Checkbox` | checked, label, indeterminate | Boolean toggle |
| `Toggle` | checked, label, size | On/off switch |
| `Badge` | variant: status/priority/plan, size | Status indicators |
| `Avatar` | src, name, size: sm/md/lg | User profile image or initials |
| `Tooltip` | content, position | Hover information |
| `Spinner` | size | Loading indicator |
| `Skeleton` | width, height, variant: text/circle/rect | Loading placeholder |

### 6.2 Molecule Components (Combinations)

| Component | Description |
|---|---|
| `FormField` | Label + Input/Select + Error message + Help text |
| `SearchInput` | Input with search icon, debounced onChange, clear button |
| `StatusBadge` | Badge with status-specific color and icon |
| `PriorityBadge` | Badge with priority-specific color and icon |
| `UserAvatar` | Avatar + name + role tooltip |
| `StatCard` | Metric value + label + trend indicator + icon |
| `EmptyState` | Illustration + message + CTA button |
| `ConfirmDialog` | Modal with title + message + confirm/cancel buttons |
| `Toast` | Success/error/warning/info notification popup |
| `DropdownMenu` | Trigger + menu items with icons and shortcuts |
| `Breadcrumb` | Navigation path with clickable segments |
| `Tabs` | Tab list + tab panels with URL sync |

### 6.3 Organism Components (Features)

| Component | Description |
|---|---|
| `TicketTable` | Full ticket list with sorting, filtering, selection, bulk actions |
| `TicketCard` | Mobile card view of a ticket with status, priority, assignee |
| `CommentThread` | List of comments with author, timestamp, internal flag, AI flag |
| `CommentForm` | Markdown input + internal toggle + attachment button + submit |
| `ChatWindow` | AI chat interface with streaming messages, KB references |
| `ChatMessage` | Single message with role icon, content, timestamp, confidence |
| `MarkdownEditor` | Split-pane Markdown editor with toolbar and live preview |
| `FileUploader` | Drag-and-drop zone + file list with progress bars |
| `NotificationBell` | Icon with unread count badge + dropdown with notification list |
| `FilterBar` | Row of filter dropdowns + active filter chips + clear all |
| `PaginationControls` | Page numbers + previous/next + items per page selector |
| `UsageMeter` | Progress bar + current/max values + percentage label |
| `SLATimer` | Countdown display with color coding for urgency |

### 6.4 Template Components (Layouts)

| Component | Description |
|---|---|
| `AuthLayout` | Centered card on gradient background for login/register |
| `AppLayout` | Sidebar + top bar + content area for authenticated pages |
| `SettingsLayout` | Secondary sidebar with settings sections + content |
| `PageHeader` | Title + breadcrumbs + action buttons |
| `TwoColumnLayout` | Main content + sidebar panel for ticket detail |

---

## 7. State Management

### 7.1 Architecture

```mermaid
graph TD
    subgraph Server State - TanStack Query
        TICKETS[Tickets Query Cache]
        KB[KB Articles Cache]
        DASHBOARD[Dashboard Stats Cache]
        NOTIFICATIONS[Notifications Cache]
        USERS[Users Cache]
    end

    subgraph Client State - Zustand
        AUTH[Auth Store: user, tokens, tenant]
        UI[UI Store: sidebar, theme, modals]
        FILTERS[Filter Store: ticket filters, sort]
    end

    subgraph URL State - React Router
        ROUTE[Route params, search params]
    end

    subgraph Local State - React useState
        FORMS[Form inputs]
        TOGGLES[UI toggles]
    end
```

### 7.2 Store Definitions

#### Auth Store (Zustand)

```typescript
interface AuthStore {
  user: User | null;
  tenant: Tenant | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshToken: () => Promise<void>;
  setUser: (user: User) => void;
}
```

#### UI Store (Zustand)

```typescript
interface UIStore {
  sidebarOpen: boolean;
  theme: 'light' | 'dark' | 'system';
  activeModal: string | null;
  
  toggleSidebar: () => void;
  setTheme: (theme: string) => void;
  openModal: (id: string) => void;
  closeModal: () => void;
}
```

### 7.3 Server State with TanStack Query

```typescript
// Key factory pattern for consistent cache keys
const ticketKeys = {
  all: ['tickets'] as const,
  lists: () => [...ticketKeys.all, 'list'] as const,
  list: (filters: TicketFilters) => [...ticketKeys.lists(), filters] as const,
  details: () => [...ticketKeys.all, 'detail'] as const,
  detail: (id: string) => [...ticketKeys.details(), id] as const,
};

// Query configuration
const queryDefaults = {
  staleTime: 30_000,        // 30 seconds
  cacheTime: 5 * 60_000,    // 5 minutes  
  refetchOnWindowFocus: true,
  retry: 2,
};
```

---

## 8. API Integration

### 8.1 HTTP Client

```typescript
// Axios instance with interceptors
const apiClient = axios.create({
  baseURL: '/api/v1',
  timeout: 10_000,
  withCredentials: true,
});

// Request interceptor: attach access token
apiClient.interceptors.request.use((config) => {
  const token = useAuthStore.getState().accessToken;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Response interceptor: handle 401, refresh token
apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status === 401) {
      await useAuthStore.getState().refreshToken();
      return apiClient.request(error.config);
    }
    throw error;
  }
);
```

### 8.2 API Service Layer

```
services/
├── api.ts            # Axios instance and interceptors
├── auth.service.ts   # login, register, refresh, logout
├── tickets.service.ts # CRUD, comments, history, assign
├── ai.service.ts     # chat (SSE), conversations
├── kb.service.ts     # articles, search, categories
├── sla.service.ts    # policies, tracking
├── billing.service.ts # subscription, invoices, portal
├── users.service.ts  # CRUD, invite
├── notifications.service.ts # list, read, preferences
└── dashboard.service.ts     # overview, stats
```

### 8.3 Type Definitions

```
types/
├── auth.types.ts     # User, LoginRequest, RegisterRequest, TokenResponse
├── ticket.types.ts   # Ticket, TicketComment, TicketHistory, TicketFilters
├── ai.types.ts       # AIConversation, AIMessage, EscalationRequest
├── kb.types.ts       # KBArticle, KBCategory, SearchResult
├── sla.types.ts      # SLAPolicy, SLATracking
├── billing.types.ts  # Subscription, Invoice, PlanTier, UsageRecord
├── notification.types.ts # Notification, NotificationPreference
├── common.types.ts   # PaginatedResponse, ApiError, SortOrder
└── tenant.types.ts   # Tenant, TenantSettings
```

---

## 9. Real-Time Features

### 9.1 Server-Sent Events for AI Streaming

```typescript
// AI chat uses SSE for streaming responses
const streamAIResponse = (ticketId: string, message: string) => {
  const eventSource = new EventSource(
    `/api/v1/ai/chat?ticket_id=${ticketId}&message=${encodeURIComponent(message)}`
  );
  
  eventSource.onmessage = (event) => {
    const data = JSON.parse(event.data);
    // Append token to chat message
    appendToMessage(data.token);
  };
  
  eventSource.addEventListener('done', (event) => {
    const data = JSON.parse(event.data);
    // Final message with confidence score
    finalizeMessage(data);
    eventSource.close();
  });
};
```

### 9.2 Polling for Real-Time Updates

For ticket list and notifications, we use smart polling rather than WebSockets to keep infrastructure simple:

| Feature | Poll Interval | Strategy |
|---|---|---|
| Notification count | 30 seconds | Simple GET, badge update |
| Ticket list | 60 seconds | Refetch current page only if window focused |
| Ticket detail | 30 seconds | Refetch comments and status |
| Dashboard stats | 60 seconds | Refetch all stat cards |
| Escalation queue | 15 seconds | Agents need near-real-time queue |

### 9.3 Future WebSocket Upgrade Path

Phase 6 (post-launch) can add WebSockets for:
- Instant ticket notifications
- Live typing indicators in ticket comments
- Real-time dashboard updates
- Collaborative ticket viewing (who is viewing this ticket)

---

## 10. Responsive Design Strategy

### 10.1 Breakpoints

```
sm:  640px   — Mobile landscape
md:  768px   — Tablet
lg:  1024px  — Small desktop
xl:  1280px  — Standard desktop
2xl: 1536px  — Large desktop
```

### 10.2 Responsive Behavior Matrix

| Component | Mobile < 768px | Tablet 768-1024px | Desktop > 1024px |
|---|---|---|---|
| Sidebar | Hidden, hamburger overlay | Collapsed icons only | Full width with labels |
| Ticket List | Card view, stacked | Card view, 2 columns | Full table view |
| Ticket Detail | Single column, stacked | Single column with sheet sidebar | Two-column layout |
| Dashboard | Single column metrics | 2-column grid | 4-column grid |
| AI Chat | Full screen overlay | Side panel (40%) | Side panel (33%) |
| Navigation | Bottom tab bar (4 items) | Sidebar icons | Full sidebar |
| Forms | Full width, stacked | Full width, stacked | Two-column layout |
| Modals | Full screen sheet | Centered, 80% width | Centered, max 640px |

### 10.3 Touch Targets

All interactive elements on mobile have a minimum touch target of 44x44px per WCAG guidelines.

---

## 11. Performance Optimization

### 11.1 Code Splitting

```
Route-based splitting:
├── /login          → AuthBundle (lazy)
├── /dashboard      → DashboardBundle (lazy)  
├── /tickets        → TicketsBundle (lazy)
├── /tickets/:id    → TicketDetailBundle (lazy)
├── /ai/chat        → AIChatBundle (lazy)
├── /kb/*           → KBBundle (lazy)
├── /admin/*        → AdminBundle (lazy)
```

### 11.2 Bundle Targets

| Metric | Target | Strategy |
|---|---|---|
| Initial JS bundle | < 150KB gzipped | Code splitting, tree shaking |
| First Contentful Paint | < 1.5s | CDN, preload critical CSS, font-display: swap |
| Time to Interactive | < 3s | Lazy loading, async chunks |
| Largest Contentful Paint | < 2.5s | Optimized images, skeleton screens |
| Cumulative Layout Shift | < 0.1 | Explicit dimensions, skeleton placeholders |

### 11.3 Optimization Techniques

- **React.memo** on expensive list items (TicketRow, CommentItem)
- **useMemo/useCallback** for expensive computations and stable references
- **Virtual scrolling** via react-virtuoso for ticket lists > 100 items
- **Image optimization** via responsive srcsets and WebP format
- **Prefetching** ticket detail data on hover over ticket row
- **Debounced search** with 300ms debounce on search inputs
- **Stale-while-revalidate** via TanStack Query default behavior

---

## 12. Accessibility

### 12.1 WCAG 2.1 AA Requirements

| Requirement | Implementation |
|---|---|
| **Color Contrast** | All text meets 4.5:1 ratio (AA). Verified with axe-core. |
| **Keyboard Navigation** | All interactive elements reachable via Tab. Custom focus styles visible. |
| **Screen Reader** | Semantic HTML, ARIA labels, live regions for dynamic content |
| **Focus Management** | Focus trapped in modals, returned on close. Skip navigation link. |
| **Form Labels** | Every input has an associated label. Error messages linked via aria-describedby. |
| **Status Updates** | Toast notifications use aria-live="polite". AI streaming uses aria-live="assertive". |
| **Reduced Motion** | Animations respect prefers-reduced-motion media query. |
| **Images** | All images have alt text. Decorative images use alt="". |

### 12.2 Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+K` / `Cmd+K` | Open command palette / global search |
| `N` | New ticket (when not in input) |
| `J` / `K` | Navigate up/down in ticket list |
| `Enter` | Open selected ticket |
| `Escape` | Close modal/drawer |
| `?` | Show keyboard shortcuts help |

---

## Appendix: Frontend Directory Structure

```
frontend/src/
├── components/
│   ├── atoms/
│   │   ├── Button/
│   │   │   ├── Button.tsx
│   │   │   ├── Button.test.tsx
│   │   │   └── index.ts
│   │   ├── Input/
│   │   ├── Badge/
│   │   ├── Avatar/
│   │   ├── Spinner/
│   │   ├── Skeleton/
│   │   ├── Tooltip/
│   │   ├── Toggle/
│   │   └── Checkbox/
│   ├── molecules/
│   │   ├── FormField/
│   │   ├── SearchInput/
│   │   ├── StatusBadge/
│   │   ├── PriorityBadge/
│   │   ├── StatCard/
│   │   ├── EmptyState/
│   │   ├── ConfirmDialog/
│   │   ├── Toast/
│   │   ├── DropdownMenu/
│   │   ├── Breadcrumb/
│   │   └── Tabs/
│   ├── organisms/
│   │   ├── TicketTable/
│   │   ├── TicketCard/
│   │   ├── CommentThread/
│   │   ├── CommentForm/
│   │   ├── ChatWindow/
│   │   ├── ChatMessage/
│   │   ├── MarkdownEditor/
│   │   ├── FileUploader/
│   │   ├── NotificationBell/
│   │   ├── FilterBar/
│   │   ├── PaginationControls/
│   │   ├── UsageMeter/
│   │   └── SLATimer/
│   └── templates/
│       ├── AuthLayout/
│       ├── AppLayout/
│       ├── SettingsLayout/
│       ├── PageHeader/
│       └── TwoColumnLayout/
├── pages/
│   ├── auth/
│   │   ├── LoginPage.tsx
│   │   ├── RegisterPage.tsx
│   │   └── ForgotPasswordPage.tsx
│   ├── dashboard/
│   │   └── DashboardPage.tsx
│   ├── tickets/
│   │   ├── TicketListPage.tsx
│   │   ├── TicketDetailPage.tsx
│   │   └── NewTicketPage.tsx
│   ├── ai/
│   │   └── AIChatPage.tsx
│   ├── kb/
│   │   ├── ArticleListPage.tsx
│   │   ├── ArticleDetailPage.tsx
│   │   └── ArticleEditorPage.tsx
│   ├── admin/
│   │   ├── UsersPage.tsx
│   │   ├── SettingsPage.tsx
│   │   ├── SLAPoliciesPage.tsx
│   │   ├── BillingPage.tsx
│   │   └── AuditLogPage.tsx
│   └── escalations/
│       └── EscalationQueuePage.tsx
├── hooks/
│   ├── useAuth.ts
│   ├── useTickets.ts
│   ├── useAIChat.ts
│   ├── useKB.ts
│   ├── useNotifications.ts
│   ├── useDashboard.ts
│   ├── useDebounce.ts
│   ├── useMediaQuery.ts
│   └── useKeyboardShortcut.ts
├── services/
│   ├── api.ts
│   ├── auth.service.ts
│   ├── tickets.service.ts
│   ├── ai.service.ts
│   ├── kb.service.ts
│   ├── sla.service.ts
│   ├── billing.service.ts
│   ├── users.service.ts
│   ├── notifications.service.ts
│   └── dashboard.service.ts
├── stores/
│   ├── auth.store.ts
│   ├── ui.store.ts
│   └── filters.store.ts
├── types/
│   ├── auth.types.ts
│   ├── ticket.types.ts
│   ├── ai.types.ts
│   ├── kb.types.ts
│   ├── sla.types.ts
│   ├── billing.types.ts
│   ├── notification.types.ts
│   ├── common.types.ts
│   └── tenant.types.ts
├── utils/
│   ├── format.ts
│   ├── date.ts
│   ├── validation.ts
│   └── constants.ts
├── App.tsx
├── router.tsx
├── main.tsx
└── index.css
```
