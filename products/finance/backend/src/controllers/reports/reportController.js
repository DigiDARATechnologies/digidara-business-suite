import { Op } from 'sequelize';
import Client from '../../models/Client.js';
import Expense from '../../models/Expense.js';
import Invoice from '../../models/Invoice.js';
import Student from '../../models/Student.js';

export const getDashboardSummary = async (req, res, next) => {
  try {
    const tenantId = req.user.tenantId;
    const totalClients = await Client.count({ where: { tenantId } });
    const totalStudents = await Student.count({ where: { tenantId } });
    const totalInvoices = await Invoice.count({ where: { tenantId } });
    const totalExpenses = await Expense.count({ where: { tenantId } });
    
    res.json({
      success: true,
      data: {
        totalClients,
        totalStudents,
        totalInvoices,
        totalExpenses
      }
    });
  } catch (error) {
    next(error);
  }
};

export const generateReport = async (req, res, next) => {
  try {
    const tenantId = req.user.tenantId;
    const { startDate, endDate, type = 'financial' } = req.body;

    const dateFilter = {};
    if (startDate && endDate) {
      dateFilter.createdAt = {
        [Op.between]: [new Date(startDate), new Date(endDate)]
      };
    } else if (startDate) {
      dateFilter.createdAt = { [Op.gte]: new Date(startDate) };
    } else if (endDate) {
      dateFilter.createdAt = { [Op.lte]: new Date(endDate) };
    }

    if (type === 'financial') {
      const invoices = await Invoice.findAll({ where: { tenantId, ...dateFilter } });
      const expenses = await Expense.findAll({ where: { tenantId, ...dateFilter } });

      const totalRevenue = invoices.reduce((sum, inv) => sum + Number(inv.amount || 0), 0);
      const totalExpenses = expenses.reduce((sum, exp) => sum + Number(exp.amount || 0), 0);

      return res.json({
        success: true,
        message: 'Report generated successfully',
        data: {
          period: { startDate, endDate },
          summary: {
            totalRevenue,
            totalExpenses,
            netProfit: totalRevenue - totalExpenses
          },
          details: {
            invoicesCount: invoices.length,
            expensesCount: expenses.length
          }
        }
      });
    }

    // Default fallback
    return res.status(400).json({
      success: false,
      message: `Unknown report type: ${type}`,
      data: null
    });
  } catch (error) {
    next(error);
  }
};
