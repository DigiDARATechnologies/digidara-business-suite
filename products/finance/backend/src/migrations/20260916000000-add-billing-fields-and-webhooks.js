export const up = async ({ context: queryInterface }) => {
  const { Sequelize } = queryInterface;
  
  await queryInterface.addColumn('Tenants', 'providerCustomerId', {
    type: Sequelize.STRING,
    allowNull: true,
  });

  await queryInterface.addColumn('Tenants', 'billingEmail', {
    type: Sequelize.STRING,
    allowNull: true,
  });

  await queryInterface.addColumn('TenantSubscriptions', 'providerSubscriptionId', {
    type: Sequelize.STRING,
    allowNull: true,
  });

  await queryInterface.addColumn('TenantSubscriptions', 'currentPeriodStart', {
    type: Sequelize.DATE,
    allowNull: true,
  });

  await queryInterface.addColumn('TenantSubscriptions', 'currentPeriodEnd', {
    type: Sequelize.DATE,
    allowNull: true,
  });

  await queryInterface.addColumn('TenantSubscriptions', 'cancelAtPeriodEnd', {
    type: Sequelize.BOOLEAN,
    allowNull: false,
    defaultValue: false,
  });

  await queryInterface.createTable('WebhookEvents', {
    eventId: {
      type: Sequelize.STRING,
      primaryKey: true,
    },
    type: {
      type: Sequelize.STRING,
      allowNull: false,
    },
    status: {
      type: Sequelize.ENUM('PENDING', 'PROCESSED', 'FAILED'),
      allowNull: false,
      defaultValue: 'PENDING',
    },
    processedAt: {
      type: Sequelize.DATE,
      allowNull: true,
    },
    createdAt: {
      type: Sequelize.DATE,
      allowNull: false,
      defaultValue: Sequelize.fn('NOW'),
    },
    updatedAt: {
      type: Sequelize.DATE,
      allowNull: false,
      defaultValue: Sequelize.fn('NOW'),
    }
  });
};

export const down = async ({ context: queryInterface }) => {
  await queryInterface.dropTable('WebhookEvents');
  await queryInterface.removeColumn('TenantSubscriptions', 'cancelAtPeriodEnd');
  await queryInterface.removeColumn('TenantSubscriptions', 'currentPeriodEnd');
  await queryInterface.removeColumn('TenantSubscriptions', 'currentPeriodStart');
  await queryInterface.removeColumn('TenantSubscriptions', 'providerSubscriptionId');
  await queryInterface.removeColumn('Tenants', 'billingEmail');
  await queryInterface.removeColumn('Tenants', 'providerCustomerId');
};
