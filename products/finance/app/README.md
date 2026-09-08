# 📊 DigiDARA Finance — AI-Powered Financial Management System

DigiDARA Finance is a full-stack web application designed for financial management, client contract tracking, student fee collection, project oversight, invoice generation, expense management, and AI-driven financial insights.

---

## 🛠️ Technology Stack

- **Frontend**: React (Vite), TailwindCSS, Framer Motion, React Icons
- **Backend**: Node.js, Express.js, Sequelize ORM
- **Database**: MySQL Server
- **Authentication**: JWT (JSON Web Tokens) with Role-Based Access Control (Admin / Staff)
- **Tooling**: Concurrently, Dotenv, Sequelize CLI / Custom Migration Runner

---

## 📁 Repository Structure

```text
DigiDARA_Finance/
├── backend/
│   ├── migrations/          # Database migration scripts
│   ├── scripts/             # Migration CLI runners
│   ├── src/
│   │   ├── config/          # DB connection & environment validator
│   │   ├── controllers/     # API controllers (Clients, Students, Projects, Invoices, Expenses, etc.)
│   │   ├── middleware/      # Auth, error handling, rate limiting
│   │   ├── models/          # Sequelize models & associations
│   │   ├── routes/          # Express API routes
│   │   ├── services/        # Business logic & payment services
│   │   └── server.js        # Backend entry point
│   └── .env                 # Backend environment variables
│
├── frontend/
│   ├── src/
│   │   ├── app/             # Application routes & layout wrapper
│   │   ├── components/      # UI components (DataTable, Pagination, StatCard, Modal, etc.)
│   │   ├── context/         # React Context providers (Auth, Toast)
│   │   ├── features/        # Feature pages (Clients, Students, Projects, Invoices, Expenses)
│   │   └── services/        # Axios API HTTP client
│   └── package.json
│
├── package.json             # Root package.json with concurrent dev runner
└── README.md                # Project documentation
```

---

## 🗄️ Database Creation & Setup (MySQL)

### Step 1: Install MySQL
Ensure **MySQL Server** (version 8.0 or later) is installed and running on your system. You can use MySQL Workbench, phpMyAdmin, or the MySQL Command Line Client.

### Step 2: Create Database
Open your MySQL terminal or Workbench and run the SQL command to create the database:

```sql
CREATE DATABASE digidara_finance;
```

---

## ⚙️ Environment Configuration

Create or update the `.env` file in the `backend/` directory:

`backend/.env`:
```env
PORT=5000
DB_HOST=localhost
DB_PORT=3306
DB_NAME=digidara_finance
DB_USER=root
DB_PASSWORD=Sanjay@072002

JWT_SECRET=digidara_finance_secret_key_2026
GROQ_API_KEY=your_groq_api_key_here

DEFAULT_ADMIN_USERNAME=admin
DEFAULT_ADMIN_EMAIL=admin@digidara.com
DEFAULT_ADMIN_PASSWORD=Admin@12345678
```

---

## 🚀 How to Install & Run the Project

### 1. Install Dependencies
Run the following command from the project root directory to install packages for both backend and frontend:

```bash
npm run install:all
```

*(Alternatively, run `npm install` inside both `backend/` and `frontend/` folders).*

---

### 2. Run Database Migrations
Run the migration command to automatically create all required database tables (`Clients`, `Students`, `Projects`, `Invoices`, `Payments`, `Expenses`, `Users`, `AuditLogs`, etc.):

```bash
npm run migrate:up --prefix backend
```

---

### 3. Start the Local Development Server
From the root directory, start both the backend and frontend concurrently:

```bash
npm run dev
```

- **Frontend App**: [http://localhost:5173](http://localhost:5173)
- **Backend API**: [http://localhost:5000](http://localhost:5000)

---

## 🔑 Default Admin Credentials

When the backend starts for the first time, a default admin user is seeded automatically using the values in `backend/.env`:

- **Email**: `admin@digidara.com`
- **Password**: `Admin@12345678`

---

## 🌟 Key Application Features

### 1. 🏢 Client Accounts (`/clients`)
- Tracks Client records and agreed **Total Project Contract Value**.
- Automatically calculates **Billed Amount**, **Collected Amount**, and **Unbilled Remaining Contract Balance** (`Contract Value - Billed`).
- Supports updating contract value when clients add new project requirements.

### 2. 🎓 Student Finance (`/student-finance`)
- Tracks Student registrations, courses, and course fees.
- Allows recording partial or full fee payments with receipt tracking.
- Shows real-time outstanding fee balances per student.

### 3. 📁 Projects Management (`/projects`)
- Links projects to either a **Client** OR a **Student** (one or the other, not both).
- Tracks project name, start date, optional end date, budget (₹), and status (`Not Started`, `In Progress`, `Completed`, `Delayed`).
- **Automated Overdue Detection**: Automatically flags and visually badges projects as **⚠️ Overdue** if the end date has passed and the status is not completed.

### 4. 📄 Invoices & Billing (`/invoice`)
- Generates GST-compliant invoices with continuous auto-numbering.
- Links invoices directly to client accounts to update financial balances in real-time.
- Displays live client contract budget and unbilled balance inside the invoice form.
- PDF download & payment status management (`Paid`, `Unpaid`, `Overdue`).

### 5. 💸 Cost & Expense Management (`/expenses`)
- Records operational expenses with category tracking and Type (`Direct` vs `Indirect`).
- Includes interactive date filters (Today, Yesterday, This Week, This Month, Custom Range calendar picker).

### 6. 📊 Clickable StatCards & Breakdown Popups
- Clicking on any metric StatCard across the dashboard opens a detailed **Modal Popup** showing the itemized breakdown.

### 7. 📄 Page-by-Page Table Pagination
- All data tables support configurable page sizes (`10`, `25`, `50`, `100` entries per page) with page navigation controls.

---

## 🧪 Testing & Verification Commands

```bash
# Run backend tests
npm test --prefix backend

# Build frontend production bundle
npm run build --prefix frontend
```
