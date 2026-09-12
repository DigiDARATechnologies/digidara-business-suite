import { fetchWithAuth } from "@/lib/fetch-with-auth";

/**
 * API Configuration and Service Functions
 * Centralized API client for all backend communication
 */

const API_BASE_URL = "/api";

export interface Employee {
  id?: number;
  name: string;
  email: string;
  department: string;
  role: string;
  salary: number;
  joining_date: string;
  status?: string;
}

export interface EmployeeStats {
  total: number;
  active: number;
  inactive: number;
  wfh: number;
}

/**
 * Generic fetch wrapper with error handling
 * @param endpoint - API endpoint
 * @param options - Fetch options
 * @returns Response data
 */
export async function fetchAPI<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const url = `${API_BASE_URL}${endpoint}`;
  
  try {
    const response = await fetchWithAuth(url, options);
    
    // Parse response body
    const data = await response.json();
    
    if (!response.ok) {
      throw new Error(data.error || data.message || `HTTP error! status: ${response.status}`);
    }
    
    return data.data as T;
  } catch (error) {
    console.error(`API Error [${options.method || 'GET'}] ${url}:`, error);
    throw error;
  }
}

/**
 * Get all employees
 * @returns Array of employees
 */
export async function getEmployees(): Promise<Employee[]> {
  return fetchAPI<Employee[]>('/employees');
}

/**
 * Get a single employee by ID
 * @param id - Employee ID
 * @returns Employee object
 */
export async function getEmployee(id: number): Promise<Employee> {
  return fetchAPI<Employee>(`/employees/${id}`);
}

/**
 * Create a new employee
 * @param employeeData - Employee data
 * @returns Created employee
 */
export async function createEmployee(employeeData: Partial<Employee>): Promise<Employee> {
  return fetchAPI<Employee>('/employees', {
    method: 'POST',
    body: JSON.stringify(employeeData),
  });
}

/**
 * Update an employee
 * @param id - Employee ID
 * @param employeeData - Updated employee data
 * @returns Updated employee
 */
export async function updateEmployee(id: number, employeeData: Partial<Employee>): Promise<Employee> {
  return fetchAPI<Employee>(`/employees/${id}`, {
    method: 'PUT',
    body: JSON.stringify(employeeData),
  });
}

/**
 * Delete an employee
 * @param id - Employee ID
 */
export async function deleteEmployee(id: number): Promise<void> {
  await fetchAPI<void>(`/employees/${id}`, {
    method: 'DELETE',
  });
}

/**
 * Get employee statistics
 * @returns Statistics object
 */
export async function getStats(): Promise<EmployeeStats> {
  return fetchAPI<EmployeeStats>('/employees/stats');
}

/**
 * Get weekly attendance stats for chart
 */
export async function getWeeklyAttendance(date?: string): Promise<any[]> {
  const url = date ? `/attendance/stats/weekly?date=${date}` : '/attendance/stats/weekly';
  return fetchAPI<any[]>(url);
}

/**
 * Get attendance summary
 */
export async function getAttendanceSummary(): Promise<any> {
    return fetchAPI<any>('/attendance/summary');
}

/**
 * Get announcements for dashboard
 */
export async function getAnnouncements(): Promise<any[]> {
  return fetchAPI<any[]>('/notifications/announcements');
}

/**
 * Get upcoming events
 */
export async function getUpcomingEvents(): Promise<any[]> {
  return fetchAPI<any[]>('/notifications/events');
}

/**
 * Get recent check-ins for dashboard
 * @returns Array of recent check-ins
 */
export async function getRecentCheckins(): Promise<any[]> {
  return fetchAPI<any[]>('/checkin/recent');
}

// Export API base URL for other uses
export { API_BASE_URL };
