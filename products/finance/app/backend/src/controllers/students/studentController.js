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
import { runStudentFeeReminderAgent } from '../../services/students/studentFeeReminderService.js';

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

const hasInvalidFees = (fees) => fees !== null && (!Number.isFinite(fees) || fees < 0);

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
  if (hasInvalidFees(fees)) {
    res.status(400);
    throw new Error('Fees must be a positive number.');
  }
  if (payload.feeDueDate && !/^\d{4}-\d{2}-\d{2}$/.test(payload.feeDueDate)) { res.status(400); throw new Error('Fee due date must use YYYY-MM-DD.'); }

  // ── Duplicate Check ──
  const existing = await Student.findOne({ where: { email } });
  if (existing) {
    res.status(409);
    throw new Error('A student with this email already exists.');
  }

  const student = await Student.create(payload);
  await recordAuditEvent({ action: 'STUDENT_CREATED', entityType: 'Student', entityId: student.id, description: 'Student created.', afterData: student, context: auditContextFromRequest(req) });
  await runStudentFeeReminderAgent('student_created', auditContextFromRequest(req), { studentId: student.id });
  res.status(201).json(student);
});

// @desc  Get all students
// @route GET /api/students
export const getStudents = asyncHandler(async (req, res) => {
  const students = await Student.findAll();
  const balances = await getStudentPaymentSummaries(students);
  const deletionChecks = await Promise.all(students.map(async (student) => ({
    invoiceCount: await Invoice.count({ where: { studentId: student.id } }),
    paymentCount: await Payment.count({ where: { studentId: student.id } }),
    projectCount: await Project.count({ where: { studentId: student.id } }),
  })));
  res.status(200).json(students.map((student, index) => ({ ...student.toJSON(), ...balances[index], deletionCheck: deletionChecks[index] })));
});

// @desc  Get single student by ID
// @route GET /api/students/:id
export const getStudentById = asyncHandler(async (req, res) => {
  const student = await Student.findByPk(req.params.id);
  if (!student) {
    res.status(404);
    throw new Error('Student not found.');
  }
  res.status(200).json({ ...student.toJSON(), ...await calculateStudentBalance(student.id) });
});

// @desc  Update a student
// @route PUT /api/students/:id
export const updateStudent = asyncHandler(async (req, res) => {
  const payload = studentPayload(req.body);
  const { email, fees } = payload;

  const student = await Student.findByPk(req.params.id);
  if (!student) {
    res.status(404);
    throw new Error('Student not found.');
  }

  if (email && !isValidEmail(email)) {
    res.status(400);
    throw new Error('Please provide a valid email address.');
  }
  if (hasInvalidFees(fees)) {
    res.status(400);
    throw new Error('Fees must be a positive number.');
  }
  if (payload.feeDueDate && !/^\d{4}-\d{2}-\d{2}$/.test(payload.feeDueDate)) { res.status(400); throw new Error('Fee due date must use YYYY-MM-DD.'); }

  // If email is changing, check it's not taken by another student
  if (email && email !== student.email) {
    const existing = await Student.findOne({ where: { email } });
    if (existing) {
      res.status(409);
      throw new Error('A student with this email already exists.');
    }
  }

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
  const student = await Student.findByPk(req.params.id);
  if (!student) {
    res.status(404);
    throw new Error('Student not found.');
  }
  const [invoiceCount, paymentCount, projectCount] = await Promise.all([
    Invoice.count({ where: { studentId: student.id } }),
    Payment.count({ where: { studentId: student.id } }),
    Project.count({ where: { studentId: student.id } }),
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
