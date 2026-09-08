# DigiDARA Finance

DigiDARA Finance is a full-stack finance management application for tracking student fees, client billing, invoices, expenses, reports, and authenticated dashboard workflows. The product is built with a React + Vite frontend and an Express + MySQL backend.

The application is designed as an internal operations dashboard: clean navigation, protected finance modules, data-focused screens, export support, and a professional interface for repeated daily use.

## Project Snapshot

| Area | Details |
| --- | --- |
| Product type | Finance operations dashboard |
| Frontend | React, Vite, Tailwind CSS, React Router, Axios, Recharts |
| Backend | Node.js, Express, Sequelize, MySQL, JWT |
| Authentication | Register/login flow with JWT-protected API routes |
| Main users | Admins, finance operators, account managers |
| Core modules | Dashboard, students, clients, invoices, expenses, reports, settings |
| Local frontend | `http://localhost:5173` |
| Local backend | `http://localhost:5000` |
| API base URL | `http://localhost:5000/api` |

## Current Capability Map

| Module | Purpose | Status |
| --- | --- | --- |
| Authentication | User registration, login, logout, persisted session state | Active |
| Dashboard | High-level financial overview and summary cards | Active |
| Student Finance | Student records, fees, status tracking, CRUD workflow | Active |
| Client Finance | Client records, billing amounts, status tracking, CRUD workflow | Active |
| Invoices | Invoice list, invoice detail interactions, export-oriented UI | Active |
| Expenses | Expense entry and expense management | Active |
| Reports | Dashboard summaries and report generation endpoint | Active |
| Settings | Company, user, invoice, theme, notification, and security screens | Active UI |
| Invoice Create/Preview Pages | Dedicated placeholder route files exist but are not implemented | Pending |

## User Workflow

1. Start the backend and frontend.
2. Open the frontend at `http://localhost:5173`.
3. Register a user from `/register` if no account exists.
4. Log in from `/login`.
5. Use the dashboard for the financial overview.
6. Manage students, clients, invoices, and expenses through the protected modules.
7. Generate or review reports from the reports area.
8. Use settings to review company, user, invoice, notification, theme, and security preferences.

## Application Architecture

```text
DigiDARA_Finance/
|-- package.json                 Root scripts for install, dev, and build
|-- backend/
|   |-- app.js                   Express app, middleware, and route registration
|   |-- server.js                Database connection, model sync, and server startup
|   |-- config/db.js             Sequelize MySQL connection
|   |-- controllers/             Request handlers and business validation
|   |-- middleware/              Auth, async, and error middleware
|   |-- models/                  Sequelize models
|   |-- routes/                  Express route definitions
|   `-- utils/                   JWT token utility
`-- frontend/
    |-- src/
    |   |-- components/          Shared UI components
    |   |-- context/             Auth and toast providers
    |   |-- layouts/             Main authenticated layout
    |   |-- pages/               Route-level screens
    |   |-- routes/              React Router configuration
    |   |-- services/            API service wrappers
    |   `-- utils/               Export and helper utilities
    |-- package.json             Frontend scripts and dependencies
    `-- vite.config.js           Vite configuration
```

## Backend Flow

1. `server.js` loads all Sequelize models.
2. The backend connects to MySQL through `config/db.js`.
3. Sequelize syncs the registered models with `sequelize.sync({ alter: true })`.
4. Express starts on `PORT`, defaulting to `5000`.
5. Auth routes remain public.
6. Finance and report routes are protected by JWT middleware.

## Frontend Flow

1. React Router exposes public authentication pages.
2. Protected routes are guarded by `PrivateRoute`.
3. `MainLayout` renders the sidebar, navbar, page content, and footer.
4. `AuthContext` stores user state and login/logout behavior.
5. `services/api.js` attaches the JWT token to outgoing API requests.
6. A `401` response clears local auth data and redirects the user to `/login`.

## API Routes

| Method | Route | Access | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/auth/register` | Public | Create a user account |
| `POST` | `/api/auth/login` | Public | Log in and receive a JWT |
| `GET` | `/api/students` | Protected | List students |
| `POST` | `/api/students` | Protected | Create a student |
| `GET` | `/api/students/:id` | Protected | Get one student |
| `PUT` | `/api/students/:id` | Protected | Update a student |
| `DELETE` | `/api/students/:id` | Protected | Delete a student |
| `GET` | `/api/clients` | Protected | List clients |
| `POST` | `/api/clients` | Protected | Create a client |
| `GET` | `/api/clients/:id` | Protected | Get one client |
| `PUT` | `/api/clients/:id` | Protected | Update a client |
| `DELETE` | `/api/clients/:id` | Protected | Delete a client |
| `GET` | `/api/invoices` | Protected | List invoices |
| `POST` | `/api/invoices` | Protected | Create an invoice |
| `GET` | `/api/invoices/:id` | Protected | Get one invoice |
| `PUT` | `/api/invoices/:id` | Protected | Update an invoice |
| `DELETE` | `/api/invoices/:id` | Protected | Delete an invoice |
| `GET` | `/api/expenses` | Protected | List expenses |
| `POST` | `/api/expenses` | Protected | Create an expense |
| `GET` | `/api/expenses/:id` | Protected | Get one expense |
| `PUT` | `/api/expenses/:id` | Protected | Update an expense |
| `DELETE` | `/api/expenses/:id` | Protected | Delete an expense |
| `GET` | `/api/reports/dashboard` | Protected | Dashboard report summary |
| `POST` | `/api/reports/generate` | Protected | Generate a report |

Protected requests require:

```text
Authorization: Bearer <token>
```

## Environment Setup

Create or update `backend/.env`:

```env
PORT=5000
DB_HOST=localhost
DB_PORT=3306
DB_NAME=your_database_name
DB_USER=your_mysql_user
DB_PASSWORD=your_mysql_password
JWT_SECRET=your_jwt_secret
NODE_ENV=development
```

Make sure the MySQL database exists before starting the backend.

## Install

Install every workspace dependency from the project root:

```bash
npm run install:all
```

Install only one layer when needed:

```bash
npm install
npm install --prefix backend
npm install --prefix frontend
```

## Run

Run the full application from the project root:

```bash
npm run dev
```

Run layers separately:

```bash
npm run dev --prefix backend
npm run dev --prefix frontend
```

Start the backend without nodemon:

```bash
npm start --prefix backend
```

## Build And Quality Checks

Build the frontend:

```bash
npm run build
```

Run frontend linting:

```bash
npm run lint --prefix frontend
```

Run the backend API smoke test after the backend is running:

```bash
node backend/test-api.js
```

## Professional UI Standards

Use these standards when extending the application:

- Keep screens operational and data-focused.
- Use restrained spacing, readable tables, clear actions, and consistent cards.
- Keep finance workflows predictable: list, search/filter, create, review, update, export.
- Avoid decorative layouts that reduce scanability.
- Keep labels, empty states, validation messages, and errors concise.
- Preserve the existing sidebar and top navigation structure for authenticated modules.
- Use responsive spacing so dashboard, forms, and tables remain usable on smaller screens.

## Recommended Development Workflow

1. Pull or open the latest project state.
2. Confirm `backend/.env` is configured.
3. Start MySQL.
4. Run `npm run install:all` after dependency changes.
5. Start the app with `npm run dev`.
6. Register a local user if the database is empty.
7. Develop one module at a time.
8. Run `npm run lint --prefix frontend` for frontend changes.
9. Run `npm run build` before handoff.
10. Smoke-test login, dashboard loading, create/edit/delete flows, and protected route behavior.

## Troubleshooting

| Issue | Resolution |
| --- | --- |
| Frontend cannot log in | Confirm backend is running on `http://localhost:5000` |
| Backend exits on startup | Check `backend/.env` and confirm the MySQL database exists |
| Protected routes redirect to login | Register/login again and confirm a token exists in local storage |
| API requests fail with `401` | Token may be missing, invalid, or expired |
| Port `5000` is busy | Change `PORT` in `backend/.env` and update frontend API URLs |
| Port `5173` is busy | Vite may select the next available port shown in the terminal |

## Handoff Notes

- There are no hardcoded default login credentials in the project.
- User passwords are stored as hashes in MySQL.
- The local test script creates a temporary account using a timestamped email.
- `frontend/src/pages/Invoice/CreateInvoice.jsx` and `frontend/src/pages/Invoice/InvoicePreview.jsx` are empty placeholders.
- `frontend/src/layouts/DashboardLayout.jsx` is currently empty.
- The frontend API base URL is currently hardcoded in `services/api.js` and `AuthContext.jsx`.
