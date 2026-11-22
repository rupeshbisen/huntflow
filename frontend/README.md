# HuntFlow Frontend — Next.js 16 Dashboard

The frontend for **HuntFlow** is a modern, high-performance web dashboard built with **Next.js 16 (App Router)**, **React 19**, **Tailwind CSS v4**, and **Turbopack**.

It provides a unified command center for candidate profile management, platform account syncing, pgvector semantic job matching, live Playwright automation telemetry, and application pipeline CRM tracking.

---

## 🚀 Tech Stack

- **Framework**: [Next.js 16 (App Router)](https://nextjs.org/)
- **Build Engine**: [Turbopack](https://nextjs.org/docs/architecture/turbopack)
- **UI Library**: [React 19](https://react.dev/)
- **Styling**: [Tailwind CSS v4](https://tailwindcss.com/)
- **Icons**: [Lucide React](https://lucide.dev/)
- **Language**: [TypeScript 5](https://www.typescriptlang.org/) (strict mode)
- **Package Manager**: [pnpm](https://pnpm.io/)

---

## 📁 Directory Structure

```
frontend/
├── public/                 # Static assets (favicons, SVGs)
├── src/
│   ├── app/
│   │   ├── layout.tsx      # Root layout with Google font preloads & dark theme
│   │   ├── page.tsx        # Central HuntFlow dashboard view
│   │   └── globals.css     # Tailwind v4 directives & glassmorphic styling
│   ├── components/         # Modular UI components
│   │   ├── Navbar.tsx             # Header navigation & platform status indicators
│   │   ├── JobFeed.tsx            # Ingested job list with pgvector fit badges & actions
│   │   ├── TelemetryStage.tsx     # Live SSE streaming Playwright execution console
│   │   ├── ProfileView.tsx        # Master candidate profile & skill editor
│   │   ├── PlatformModal.tsx      # Platform account connection & session cookie manager
│   │   ├── DaemonSettingsModal.tsx # 24/7 cloud hunting schedule & threshold controls
│   │   └── InterviewModal.tsx     # AI-generated STAR interview prep dossiers
│   ├── services/
│   │   └── api.ts          # Typed REST API client communicating with FastAPI backend
│   └── types/
│       └── index.ts        # TypeScript domain models (CandidateProfile, JobListing, etc.)
├── next.config.ts          # Next.js configuration (Turbopack loaders & API proxy rewrites)
├── tsconfig.json           # Path aliases (@/* -> ./src/*)
├── eslint.config.mjs       # ESLint 9 configuration
└── package.json            # Scripts and dependencies
```

---

## ⚡ Development Workflow

### Prerequisites
- [Node.js 20+](https://nodejs.org/)
- [pnpm](https://pnpm.io/) (`corepack enable pnpm`)

### 1. Install Dependencies
```bash
pnpm install
```

### 2. Start the Development Server
```bash
pnpm dev
```
The application will start on `http://localhost:3000`.

### 3. Build for Production
```bash
pnpm build
```

### 4. Run Production Server
```bash
pnpm start
```

### 5. Lint Code
```bash
pnpm lint
```

---

## 🔄 Backend API Proxying

In development and production, the Next.js frontend automatically proxies `/api/*` and `/uploads/*` requests to the FastAPI backend service via `next.config.ts`:

```typescript
async rewrites() {
  const backendUrl = process.env.BACKEND_INTERNAL_URL || "http://backend:8000";
  return [
    {
      source: "/api/:path*",
      destination: `${backendUrl}/api/:path*`,
    },
    {
      source: "/uploads/:path*",
      destination: `${backendUrl}/uploads/:path*`,
    },
  ];
}
```

When running locally without Docker, `BACKEND_INTERNAL_URL` defaults to `http://localhost:8000`.
When running in Docker Compose, it resolves to `http://backend:8000`.

---

## 🎨 Theme & Styling

HuntFlow uses a dark glassmorphic design language:
- **Base Background**: `#020617` (Deep Navy / Slate 950)
- **Glass Panels**: `rgba(15, 23, 42, 0.75)` with `backdrop-filter: blur(12px)`
- **Typography**: `Plus Jakarta Sans` for clean headings and UI text, `JetBrains Mono` for code & live Playwright telemetry.
