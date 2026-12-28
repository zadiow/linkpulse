# LinkPulse Frontend Workspace

React + Vite + Tailwind CSS v4 frontend for LinkPulse link shortening, QR generation, and analytics.

## Getting Started

```bash
cd frontend
npm install
npm run dev
```

Build for production:

```bash
npm run build
```

## Environment Variables

Configure these in `frontend/.env` (see `.env.example`):

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_USE_MOCK` | `false` | Default is `false` (real FastAPI backend). Set to `true` to preview the UI using `src/api/mockAdapter.js` fake data without a backend. |
| `VITE_API_URL` | `http://localhost:8000/api/v1/workspace` | Workspace API base URL when `VITE_USE_MOCK=false`. The FastAPI adapter is mounted at `/api/v1/workspace` alongside the legacy `/api/v1` API. |
| `VITE_PUBLIC_SHORT_URL` | `http://localhost:8000` | Public base URL used for displayed short URLs and QR codes (`{VITE_PUBLIC_SHORT_URL}/{alias}`). |

## Routes

Workspace routes live in `src/routes/workspaceRoutes.jsx` so they can be merged into any parent `<Routes>`.

| Path | Layout | Description |
| --- | --- | --- |
| `/dashboard` | `DashboardLayout` | Overall performance, range selector (`24h`/`7d`/`30d`), summary cards, area chart, breakdowns, top links, and recent activity. |
| `/links/new` | `DashboardLayout` | Two-column link shortener with live URL/alias validation, expiry pills, and QR result preview. |
| `/links` | `DashboardLayout` | Manage links table with search, status filter, sort, pagination, actions menu, Edit modal, Delete confirmation, and `<QrModal />`. |
| `/links/:id` | `DashboardLayout` | Single-link analytics (including referrers), management actions, QR preview, and recent clicks. |
| `/qr` | `DashboardLayout` | QR Studio with searchable link list, foreground/background colors, size slider, PNG/SVG downloads. Supports `/qr?link=ID`. |
| `/expired` | Public | Friendly 410 Gone page for expired or quota-reached links. |
| `*` | Public | Friendly 404 Not Found page. |

## Folder Structure

```text
src/
├── api/                  # Axios client, mockAdapter, links.js, analytics.js
├── components/
│   ├── charts/           # Area, Donut, Bar, TopLinks, Countries, RecentActivity
│   ├── links/            # QrModal
│   └── ui/               # Button, Input, Badge, Card, Skeleton, ProgressBar, Modal, ConfirmDialog, EmptyState, ErrorState, CopyButton, DropdownMenu
├── hooks/                # useLinks, useAnalytics
├── layouts/
│   └── DashboardLayout/  # Persistent desktop sidebar + mobile top bar/drawer
├── lib/                  # formatters, linkValidation, qr helpers
├── pages/
│   └── workspace/        # DashboardPage, ShortenLinkPage, MyLinksPage, LinkDetailsPage, QrStudioPage, ExpiredPage, NotFoundPage
├── routes/
│   └── workspaceRoutes.jsx
└── store/
    └── sessionStore.js   # Token & user store synced with localStorage
```

## Connecting the Real FastAPI Backend

1. Start the FastAPI backend from `backend/` (`uvicorn app.main:app --port 8000`).
2. `frontend/.env` defaults already point to it (`VITE_USE_MOCK=false`, `VITE_API_URL=http://localhost:8000/api/v1/workspace`, `VITE_PUBLIC_SHORT_URL=http://localhost:8000`).
3. Restart `npm run dev` (or rebuild). Authentication uses real JWT tokens stored in `sessionStore` (`/auth/login`, `/auth/register`, `/auth/me` relative to `VITE_API_URL`).
4. `src/api/client.js` automatically attaches `Authorization: Bearer <token>` from `sessionStore` and clears the session on `401` responses.
5. Expected endpoints (relative to `VITE_API_URL`):
   - `POST /auth/register`, `POST /auth/login`, `GET /auth/me`
   - `GET /links`, `POST /links`
   - `GET /links/:id`, `PATCH /links/:id`, `DELETE /links/:id`
   - `GET /links/check-alias?alias=`
   - `GET /analytics/summary?range=`
   - `GET /analytics/timeseries?range=&group_by=&link_id=`
   - `GET /analytics/breakdown?dimension=browser|os|device|country|referrer&range=&link_id=`
   - `GET /analytics/top-links?range=`
   - `GET /analytics/recent-clicks?limit=&link_id=`
6. Expected link statuses: `ACTIVE`, `EXPIRED_BY_DATE`, `QUOTA_REACHED`, `DISABLED`.
