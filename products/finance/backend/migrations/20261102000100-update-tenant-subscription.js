// Migration to update TenantSubscriptions: add PENDING status, gracePeriodEnd, failedPaymentAttempts, unique providerSubscriptionId, and adjust status enum
module.exports = {
  up: async (queryInterface, Sequelize) => {
    // 1. Add new columns
    await queryInterface.addColumn('TenantSubscriptions', 'gracePeriodEnd', {
      type: Sequelize.DATE,
      allowNull: true,
    });
    await queryInterface.addColumn('TenantSubscriptions', 'failedPaymentAttempts', {
      type: Sequelize.INTEGER,
      allowNull: false,
      defaultValue: 0,
    });
    // 2. Change status enum to include PENDING (MySQL requires full enum list)
    await queryInterface.changeColumn('TenantSubscriptions', 'status', {
      type: Sequelize.ENUM('PENDING', 'ACTIVE', 'TRIALING', 'PASTDUE', 'CANCELLED', 'EXPIRED'),
      allowNull: false,
      defaultValue: 'PENDING',
    });
    // 3. Add unique constraint on providerSubscriptionId
    await queryInterface.addConstraint('TenantSubscriptions', {
      fields: ['providerSubscriptionId'],
      type: 'unique',
      name: 'unique_provider_subscription_id',
    });
  },

  down: async (queryInterface, Sequelize) => {
    // Remove unique constraint
    await queryInterface.removeConstraint('TenantSubscriptions', 'unique_provider_subscription_id');
    // Remove added columns
    await queryInterface.removeColumn('TenantSubscriptions', 'gracePeriodEnd');
    await queryInterface.removeColumn('TenantSubscriptions', 'failedPaymentAttempts');
    // Revert status enum (remove PENDING)
    await queryInterface.changeColumn('TenantSubscriptions', 'status', {
      type: Sequelize.ENUM('ACTIVE', 'TRIALING', 'PASTDUE', 'CANCELLED', 'EXPIRED'),
      allowNull: false,
      defaultValue: 'ACTIVE',
    });
    // Drop the enum type created for PENDING (MySQL cleans up automatically)
  },
};

