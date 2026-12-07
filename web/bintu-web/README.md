# Bintu Web

Citation-first research assistant for university and institutional use.

## Overview

Bintu helps users add web sources, inspect them, and ask questions that are answered only from those sources. Every answer visibly shows where its information came from through inline citation markers and a detailed citation list.

## Tech Stack

- React 18
- Vite
- TypeScript (strict mode)
- React Router v6
- Tailwind CSS
- React Query (TanStack Query)
- Zod for validation

## Getting Started

### Install dependencies

```bash
cd bintu-web
npm install
```

### Run development server

```bash
npm run dev
```

The app will be available at `http://localhost:3000`.

### Build for production

```bash
npm run build
```

### Preview production build

```bash
npm run preview
```

## Project Structure

```
bintu-web/
├── index.html
├── package.json
├── vite.config.ts
├── tsconfig.json
├── tailwind.config.js
├── postcss.config.js
├── README.md
├── INTEGRATION.md
└── src/
    ├── main.tsx              # Entry point
    ├── App.tsx               # Root component with providers
    ├── routes.tsx            # Router configuration
    ├── index.css             # Tailwind imports and base styles
    ├── types/                # TypeScript type definitions
    │   ├── source.ts
    │   ├── citation.ts
    │   └── chat.ts
    ├── mocks/                # Mock data
    │   ├── sources.ts
    │   └── answers.ts
    ├── services/             # Service layer (mock → real API)
    │   ├── mockSourceService.ts
    │   └── mockAnswerService.ts
    ├── hooks/                # React Query hooks
    │   ├── useSources.ts
    │   └── useAskSource.ts
    ├── components/
    │   ├── layout/           # App shell and navigation
    │   ├── sources/          # Source library components
    │   ├── chat/             # Chat and citation components
    │   └── common/           # Reusable UI components
    ├── pages/                # Route page components
    │   ├── ResearchPage.tsx
    │   ├── SourceDetailPage.tsx
    │   ├── SourceDetailPanel.tsx
    │   └── SettingsPage.tsx
    └── lib/                  # Utilities
        ├── validation.ts
        └── format.ts
```

## Routes

| Path | Description |
|------|-------------|
| `/` | Research workspace (three-column layout) |
| `/sources/:sourceId` | Source detail page |
| `/settings` | Settings (API configuration status) |

## Features

- **Source Library**: Add, filter, inspect, refresh, and delete sources
- **Chat Interface**: Ask questions grounded in selected sources
- **Citation-First Answers**: Inline citation markers [1], [2], etc. with clickable citation cards
- **Source Detail**: Full source metadata and chunk preview
- **Responsive Design**: Desktop three-column layout, mobile tab-based layout
- **Accessibility**: WCAG AA compliant, semantic HTML, keyboard navigation, ARIA attributes

## Mock Data

This version uses mock data with no real API calls. See `INTEGRATION.md` for how to connect to the real Bintu API.

## Assumptions

1. This is a frontend-only implementation; all data operations are simulated.
2. The real Bintu API will provide equivalent endpoints for source management and question answering.
3. API keys are managed server-side; the browser never receives or stores credentials.
4. Source processing is asynchronous; a source may be in "Processing" state before becoming "Ready".
5. Mock answers are keyword-matched; the real API will use semantic search over document chunks.
6. The Inter font is loaded from Google Fonts; a self-hosted alternative can be configured.
