 // controllers/studentController.js
// PURPOSE: Full CRUD for Student records with validation and centralized error handling.

import Student from '../../models/Student.js';
import asyncHandler from '../../middleware/asyncHandler.js';
import { calculateStudentBalance, getStudentPaymentSummaries } from '../../services/payments/paymentService.js';
import Payment from '../../models/Payment.js';
import Invoice from '../../models/Invoice.js';
import Project from '../../models/Project.js';
import sequelize from '../../config/db.js';
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';
import { tenantFind, tenantFindAll, ensureTenantOwnership } from '../../utils/tenantHelpers.js';
import { runStudentFeeReminderAgent } from '../../services/students/studentFeeReminderService.js';
import EntitlementService from '../../services/saas/entitlementService.js';

// Helper: validate email format
const isValidEmail = (email) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);

const studentPayload = (body) => ({
  name: String(body.name || '').trim(),
  email: String(body.email || '').trim(),
  phone: String(body.phone || '').trim(),
  course: String(body.course || '').trim(),
  fees: body.fees === '' || body.fees === undefined || body.fees === null ? null : Number(body.fees),
  status: body.status || 'Active',
  feeDueDate: body.feeDueDate || null,
  feeRemindersEnabled: body.feeRemindersEnabled !== false,
});

const hasInvalidFees = (fees) => fees !== null && (!Number.isFinite(fees) || fees < 0 || fees > 99999999.99);

// @desc  Create a new student
// @route POST /api/students
export const createStudent = asyncHandler(async (req, res) => {
  const payload = studentPayload(req.body);
  const { name, email, fees } = payload;

  // ── Manual Validation ──
  if (!name || !email) {
    res.status(400);
    throw new Error('Name and email are required fields.');
  }
  if (!isValidEmail(email)) {
    res.status(400);
    throw new Error('Please provide a valid email address.');
  }
  if (name.length > 255) {
    res.status(400);
    throw new Error('Name cannot exceed 255 characters.');
  }
  if (email.length > 255) {
    res.status(400);
    throw new Error('Email cannot exceed 255 characters.');
  }
  if (hasInvalidFees(fees)) {
    res.status(400);
    throw new Error('Fees must be a positive number up to 99,999,999.99.');
  }
  if (payload.feeDueDate && !/^\d{4}-\d{2}-\d{2}$/.test(payload.feeDueDate)) { res.status(400); throw new Error('Fee due date must use YYYY-MM-DD.'); }

  // ── Duplicate Check ──
  // ── Duplicate Check ──
  // Removed duplicate email check: multiple students can share an email (contact info)

  const student = await sequelize.transaction(async (transaction) => {
    const createdStudent = await Student.create({ ...payload, tenantId: req.user.tenantId, createdBy: req.user.id }, { transaction });
    
    const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('students');
    await EntitlementService.incrementUsage(req.user.tenantId, 'students', 1, periodStart, periodEnd, transaction);

    await recordAuditEvent({ action: 'STUDENT_CREATED', entityType: 'Student', entityId: createdStudent.id, description: 'Student created.', afterData: createdStudent, context: auditContextFromRequest(req), transaction });
    return createdStudent;
  });
  await runStudentFeeReminderAgent('student_created', auditContextFromRequest(req), { studentId: student.id });
  
  const responseStudent = student.toJSON ? student.toJSON() : student;
  if (req.entitlementWarning) responseStudent.warning = req.entitlementWarning;
  
  res.status(201).json(responseStudent);
});

// @desc  Get all students
// @route GET /api/students
export const getStudents = asyncHandler(async (req, res) => {
  const students = await tenantFindAll(Student, req.user.tenantId);
  const balances = await getStudentPaymentSummaries(students, req.user.tenantId);
  const deletionChecks = await Promise.all(students.map(async (student) => ({
    invoiceCount: await Invoice.count({ where: { studentId: student.id, tenantId: req.user.tenantId } }),
    paymentCount: await Payment.count({ where: { studentId: student.id, tenantId: req.user.tenantId } }),
    projectCount: await Project.count({ where: { studentId: student.id, tenantId: req.user.tenantId } }),
  })));
  res.status(200).json(students.map((student, index) => ({ ...student.toJSON(), ...balances[index], deletionCheck: deletionChecks[index] })));
});

// @desc  Get single student by ID
// @route GET /api/students/:id
export const getStudentById = asyncHandler(async (req, res) => {
  const student = await tenantFind(Student, req.params.id, req.user.tenantId);
  if (!student) {
    res.status(404);
    throw new Error('Student not found.');
  }
  res.status(200).json({ ...student.toJSON(), ...await calculateStudentBalance(student.id, req.user?.tenantId) });
});

// @desc  Update a student
// @route PUT /api/students/:id
export const updateStudent = asyncHandler(async (req, res) => {
  const payload = studentPayload(req.body);
  const { email, fees } = payload;

  const student = await tenantFind(Student, req.params.id, req.user.tenantId);
  if (!student) {
    res.status(404);
    throw new Error('Student not found.');
  }

  if (email && !isValidEmail(email)) {
    res.status(400);
    throw new Error('Please provide a valid email address.');
  }
  if (payload.name && payload.name.length > 255) {
    res.status(400);
    throw new Error('Name cannot exceed 255 characters.');
  }
  if (email && email.length > 255) {
    res.status(400);
    throw new Error('Email cannot exceed 255 characters.');
  }
  if (hasInvalidFees(fees)) {
    res.status(400);
    throw new Error('Fees must be a positive number up to 99,999,999.99.');
  }
  if (payload.feeDueDate && !/^\d{4}-\d{2}-\d{2}$/.test(payload.feeDueDate)) { res.status(400); throw new Error('Fee due date must use YYYY-MM-DD.'); }

  // If email is changing, check it's not taken by another student
  // If email is changing, check it's not taken by another student
  // Removed duplicate email check: multiple students can share an email (contact info)

  const before = student.toJSON();
  await sequelize.transaction(async (transaction) => {
    await student.update(payload, { transaction });
    await recordAuditEvent({ action: 'STUDENT_UPDATED', entityType: 'Student', entityId: student.id, description: 'Student updated.', beforeData: before, afterData: student, context: auditContextFromRequest(req), transaction });
  });
  await runStudentFeeReminderAgent('student_updated', auditContextFromRequest(req), { studentId: student.id });
  res.status(200).json({ message: 'Student updated successfully', student });
});

// @desc  Delete a student
// @route DELETE /api/students/:id
export const deleteStudent = asyncHandler(async (req, res) => {
  const deletionReason = String(req.body?.reason || '').trim();
  if (!deletionReason) {
    res.status(400);
    throw new Error('Deletion reason is required.');
  }
  const student = await tenantFind(Student, req.params.id, req.user.tenantId);
  if (!student) {
    res.status(404);
    throw new Error('Student not found.');
  }
  const [invoiceCount, paymentCount, projectCount] = await Promise.all([
    Invoice.count({ where: { studentId: student.id, tenantId: req.user.tenantId } }),
    Payment.count({ where: { studentId: student.id, tenantId: req.user.tenantId } }),
    Project.count({ where: { studentId: student.id, tenantId: req.user.tenantId } }),
  ]);
  if (invoiceCount || paymentCount || projectCount) {
    res.status(409);
    throw new Error('Students with invoice, payment, or project history cannot be deleted. Retain the record for financial audit history.');
  }
  await sequelize.transaction(async (transaction) => {
    await student.destroy({ transaction });
    await recordAuditEvent({ action: 'STUDENT_DELETED', entityType: 'Student', entityId: student.id, description: 'Student without finance history deleted.', beforeData: student, metadata: { deletionReason }, context: auditContextFromRequest(req), transaction });
  });
  res.status(200).json({ message: 'Student deleted successfully' });
});
