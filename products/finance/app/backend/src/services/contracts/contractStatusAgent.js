import { Op } from 'sequelize';
import Contract from '../../models/Contract.js';
import { recordAuditEvent } from '../audit/auditService.js';

export const runContractStatusAgent = async (triggeredBy = 'agent', auditContext = null) => {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const expiredActiveContracts = await Contract.findAll({
    where: {
      status: 'Active',
      endDate: { [Op.lt]: today },
    },
  });

  const results = {
    totalEvaluated: expiredActiveContracts.length,
    completedCount: 0,
    failedCount: 0,
  };

  for (const contract of expiredActiveContracts) {
    try {
      await contract.update({ status: 'Completed', completedAt: new Date() });
      results.completedCount++;

      await recordAuditEvent({
        action: 'CONTRACT_COMPLETED_AUTO',
        entityType: 'Contract',
        entityId: contract.id,
        description: `Contract #${contract.contractNumber} was automatically marked as Completed because its end date (${contract.endDate}) has passed.`,
        afterData: contract.toJSON(),
        metadata: { triggeredBy, oldStatus: 'Active', newStatus: 'Completed', endDate: contract.endDate },
        context: auditContext || {},
      });
    } catch (err) {
      console.error(`[ContractStatusAgent] Failed to update contract #${contract.id} to Completed:`, err);
      results.failedCount++;
    }
  }

  return results;
};
