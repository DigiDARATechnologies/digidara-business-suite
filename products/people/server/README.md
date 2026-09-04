# DigiDARA People - Node.js Backend

Production-ready backend API for the DigiDARA People HR Management System built with Node.js, Express, and MySQL.

## 📋 Features

- ✅ RESTful API for Employee Management
- ✅ MySQL Database Integration
- ✅ Connection Pooling for Performance
- ✅ Input Validation
- ✅ Error Handling
- ✅ CORS Enabled
- ✅ Auto-initialization with Sample Data
- ✅ Employee Statistics Endpoint

## 🏗️ Project Structure

```
server/
│
├── config/
│   └── db.js              # Database configuration and initialization
│
├── controllers/
│   └── employeeController.js  # Business logic and request handlers
│
├── models/
│   └── employeeModel.js       # Database operations
│
├── routes/
│   └── employeeRoutes.js      # API route definitions
│
├── server.js                  # Main application entry point
├── .env                       # Environment variables
└── package.json               # Dependencies and scripts
```

## 🚀 Quick Start

### Prerequisites

- Node.js (v14 or higher)
- MySQL Server (v5.7 or higher)
- npm or yarn

### 1. Install Dependencies

```bash
cd server
npm install
```

### 2. Configure Environment Variables

Edit the `.env` file with your database credentials:

```env
PORT=5000
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=digidara_people
DB_PORT=3306
JWT_SECRET=your-secret-key
```

### 3. Setup Database

The database and tables will be created automatically when you start the server. Alternatively, you can run:

```bash
npm run setup-db
```

This will:
- Create the `digidara_people` database if it doesn't exist
- Create the `employees` table
- Insert sample employee data

### 4. Start the Server

**Development Mode (with auto-reload):**
```bash
npm run dev
```

**Production Mode:**
```bash
npm start
```

The server will start on `http://localhost:5000`

## 📡 API Endpoints

### Base URL
```
http://localhost:5000/api
```

### Health Check
```http
GET /api/health
```

Returns server and database connection status.

### Employee Endpoints

#### Get All Employees
```http
GET /api/employees
```

**Response:**
```json
{
  "success": true,
  "count": 8,
  "data": [
    {
      "id": 1,
      "name": "John Doe",
      "email": "john.doe@company.com",
      "department": "Engineering",
      "role": "Software Engineer",
      "salary": 75000,
      "joining_date": "2023-01-15",
      "status": "Active",
      "created_at": "2024-01-01T00:00:00.000Z"
    }
  ]
}
```

#### Get Single Employee
```http
GET /api/employees/:id
```

#### Create Employee
```http
POST /api/employees
Content-Type: application/json

{
  "name": "Alice Johnson",
  "email": "alice.johnson@company.com",
  "department": "Marketing",
  "role": "Marketing Specialist",
  "salary": 65000,
  "joining_date": "2024-01-01",
  "status": "Active"
}
```

**Validation Rules:**
- `name` (required): String
- `email` (required): Valid email format, must be unique
- `department` (required): String
- `role` (required): String
- `salary` (required): Number
- `joining_date` (required): Date (YYYY-MM-DD)
- `status` (optional): String, default "Active"

#### Update Employee
```http
PUT /api/employees/:id
Content-Type: application/json

{
  "name": "Updated Name",
  "salary": 80000
}
```

#### Delete Employee
```http
DELETE /api/employees/:id
```

#### Get Employee Statistics
```http
GET /api/employees/stats
```

**Response:**
```json
{
  "success": true,
  "data": {
    "total": 8,
    "active": 7,
    "inactive": 1
  }
}
```

## 🗄️ Database Schema

### employees table

| Column | Type | Constraints |
|--------|------|-------------|
| id | INT | PRIMARY KEY, AUTO_INCREMENT |
| name | VARCHAR(255) | NOT NULL |
| email | VARCHAR(255) | UNIQUE, NOT NULL |
| department | VARCHAR(100) | NOT NULL |
| role | VARCHAR(100) | NOT NULL |
| salary | INT | NOT NULL |
| joining_date | DATE | NOT NULL |
| status | VARCHAR(50) | DEFAULT 'Active' |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP |
| updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP ON UPDATE |

**Indexes:**
- `idx_email` - For fast email lookups
- `idx_department` - For department filtering
- `idx_status` - For status filtering

## 🧪 Testing the API

### Using cURL

**Get all employees:**
```bash
curl http://localhost:5000/api/employees
```

**Create employee:**
```bash
curl -X POST http://localhost:5000/api/employees \
  -H "Content-Type: application/json" \
  -d "{\"name\":\"Test User\",\"email\":\"test@company.com\",\"department\":\"IT\",\"role\":\"Developer\",\"salary\":70000,\"joining_date\":\"2024-01-01\"}"
```

### Using JavaScript Fetch

```javascript
// Fetch all employees
const response = await fetch('http://localhost:5000/api/employees');
const data = await response.json();
console.log(data);

// Create employee
const newEmployee = {
  name: 'New Employee',
  email: 'new@company.com',
  department: 'Sales',
  role: 'Sales Manager',
  salary: 80000,
  joining_date: '2024-01-01'
};

const createResponse = await fetch('http://localhost:5000/api/employees', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(newEmployee)
});

const createdData = await createResponse.json();
console.log(createdData);
```

## 🔧 Troubleshooting

### Database Connection Issues

If you see database connection errors:

1. **Verify MySQL is running:**
   ```bash
   # Windows
   net start MySQL80
   
   # Linux/Mac
   sudo systemctl status mysql
   ```

2. **Check credentials in `.env`:**
   - Ensure `DB_USER` and `DB_PASSWORD` are correct
   - Verify `DB_HOST` is `localhost` or `127.0.0.1`

3. **Create database manually:**
   ```sql
   CREATE DATABASE digidara_people;
   ```

### Port Already in Use

If port 5000 is already in use, either:
- Change the `PORT` value in `.env`
- Kill the process using port 5000

## 📝 Sample Data

The server automatically inserts 8 sample employees on first run:

1. John Doe - Software Engineer (Engineering)
2. Jane Smith - Marketing Manager (Marketing)
3. Robert Johnson - Sales Executive (Sales)
4. Emily Davis - HR Specialist (HR)
5. Michael Brown - Senior Developer (Engineering)
6. Sarah Wilson - Accountant (Finance)
7. David Lee - DevOps Engineer (Engineering)
8. Lisa Anderson - Support Lead (Customer Support)

## 🔐 Security Notes

For production deployment:

1. **Change the JWT_SECRET** to a strong random string
2. **Use environment-specific .env files** (e.g., `.env.production`)
3. **Enable HTTPS** on your server
4. **Implement authentication** before exposing CRUD operations
5. **Add rate limiting** to prevent abuse
6. **Sanitize all inputs** (already using parameterized queries)

## 📦 Dependencies

- **express** - Web framework
- **mysql2** - MySQL client with promises
- **cors** - Cross-origin resource sharing
- **dotenv** - Environment variables management
- **nodemon** (dev) - Auto-restart during development

## 🤝 Frontend Integration

Update your React frontend API calls to use the new backend:

```javascript
// Example: Fetch employees in React
const fetchEmployees = async () => {
  const response = await fetch('http://localhost:5000/api/employees');
  const data = await response.json();
  return data.data; // Array of employees
};

// Example: Create employee
const createEmployee = async (employeeData) => {
  const response = await fetch('http://localhost:5000/api/employees', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(employeeData)
  });
  const data = await response.json();
  return data.data;
};
```

## 📄 License

ISC

## 👨‍💻 Author

DigiDARA Technologies

---

**Happy Coding! 🚀**
