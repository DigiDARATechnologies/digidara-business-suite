# 📊 DigiDARA Finance — AI-Powered Financial Management System

> **Welcome Team Leads & Developers!** 👋 
> This README is designed to give you a comprehensive overview of the DigiDARA Finance module. It covers the architecture, setup instructions, and key features to help you get up to speed quickly and contribute effectively.

DigiDARA Finance is a comprehensive, full-stack web application tailored for robust financial management, client contract tracking, student fee collection, project oversight, invoice generation, expense management, and AI-driven financial insights.

---

## 📑 Table of Contents

- [Architecture & Technology Stack](#️-architecture--technology-stack)
- [Repository Structure](#-repository-structure)
- [Quick Start Guide](#-quick-start-guide)
  - [Database Setup](#1-database-setup)
  - [Environment Configuration](#2-environment-configuration)
  - [Installation & Running](#3-installation--running)
- [Default Admin Credentials](#-default-admin-credentials)
- [Key Application Features](#-key-application-features)
- [Testing & Deployment](#-testing--deployment)

---

## 🛠️ Architecture & Technology Stack

The application is built using a modern decoupled architecture (React Frontend + Node.js/Express Backend).

- **Frontend**: React (Vite), TailwindCSS, Framer Motion, React Icons
- **Backend**: Node.js, Express.js, Sequelize ORM
- **Database**: MySQL Server
- **Authentication**: JWT (JSON Web Tokens) with Role-Based Access Control (Admin / Staff)
- **Tooling**: Concurrently, Dotenv, Sequelize CLI (with Custom Migration Runner)

---

## 📁 Repository Structure

```text
DigiDARA_Finance/
├── backend/                 # Node.js Express API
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
├── frontend/                # React Vite Application
│   ├── src/
│   │   ├── app/             # Application routes & layout wrapper
│   │   ├── components/      # Reusable UI components (DataTable, Modal, etc.)
│   │   ├── context/         # React Context providers (Auth, Toast)
│   │   ├── features/        # Feature-specific pages & logic
│   │   └── services/        # Axios API HTTP client
│   └── package.json
│
├── package.json             # Root package.json with concurrent dev runner
└── README.md                # Project documentation
```

---

## 🚀 Quick Start Guide

### 1. Database Setup

Ensure **MySQL Server** (version 8.0+) is installed and running on your system. 

Open your MySQL terminal (or preferred GUI like MySQL Workbench) and run the following command to provision the database:

```sql
CREATE DATABASE digidara_finance;
```

### 2. Environment Configuration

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
> **Note for Team Leads:** Ensure that all sensitive keys (like `GROQ_API_KEY` and `JWT_SECRET`) are securely distributed to the team and not hardcoded into source control.

### 3. Installation & Running

#### Install Dependencies
From the project root directory, install all required packages for both backend and frontend:

```bash
npm run install:all
```
*(Alternatively, run `npm install` inside both `backend/` and `frontend/` folders).*

#### Run Database Migrations
Provision the required database tables automatically (`Clients`, `Students`, `Projects`, `Invoices`, `Payments`, `Expenses`, `Users`, `AuditLogs`, etc.):

```bash
npm run migrate:up --prefix backend
```

#### Start Local Development Server
Start both the backend API and frontend application concurrently:

```bash
npm run dev
```

- **Frontend App**: [http://localhost:5173](http://localhost:5173)
- **Backend API**: [http://localhost:5000](http://localhost:5000)

---

## 🔑 Default Admin Credentials

When the backend server starts for the first time, an initial admin user is seeded into the database using the values specified in `backend/.env`.

- **Email**: `admin@digidara.com`
- **Password**: `Admin@12345678`

---

## 🌟 Key Application Features

### 1. 🏢 Client Accounts (`/clients`)
- Tracks client records and agreed **Total Project Contract Value**.
- Automatically calculates **Billed Amount**, **Collected Amount**, and **Unbilled Remaining Contract Balance** (`Contract Value - Billed`).
- Accommodates contract value updates when scope changes occur.

### 2. 🎓 Student Finance (`/student-finance`)
- Tracks student registrations, enrolled courses, and related fee structures.
- Supports recording partial/full fee payments with receipt generation.
- Displays real-time outstanding balances per student.

### 3. 📁 Projects Management (`/projects`)
- Links projects exclusively to either a **Client** OR a **Student**.
- Tracks essential details: Name, Start Date, End Date, Budget (₹), and Status (`Not Started`, `In Progress`, `Completed`, `Delayed`).
- **Automated Overdue Detection**: Flags and badges projects as **⚠️ Overdue** if the deadline has passed and the project is incomplete.

### 4. 📄 Invoices & Billing (`/invoice`)
- Generates GST-compliant invoices with continuous auto-numbering.
- Tightly integrated with Client Accounts for real-time financial balance updates.
- Real-time client contract budget and unbilled balance preview inside the invoice creation form.
- Status tracking (`Paid`, `Unpaid`, `Overdue`) and PDF generation.

### 5. 💸 Cost & Expense Management (`/expenses`)
- Records operational expenses classified by category and type (`Direct` vs `Indirect`).
- Powerful interactive date filtering (Today, Yesterday, This Week, This Month, Custom Range).

### 6. 📊 Dashboard & UI/UX Experience
- **Clickable StatCards**: Clicking dashboard metric cards opens detailed modal popups showing itemized breakdowns.
- **Dynamic Pagination**: Built-in, configurable pagination across all data tables (`10`, `25`, `50`, `100` rows per page).

---

## 🧪 Testing & Deployment Commands

```bash
# Run backend test suite
npm test --prefix backend

# Build frontend production bundle
npm run build --prefix frontend
```

<!-- CI/CD pilot deployment marker. -->
