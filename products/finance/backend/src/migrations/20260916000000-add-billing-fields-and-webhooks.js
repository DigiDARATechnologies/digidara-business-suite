export const up = async (queryInterface, DataTypes) => {
  try {
    await queryInterface.addColumn('Tenants', 'providerCustomerId', {
      type: DataTypes.STRING,
      allowNull: true,
    });
  } catch (err) {}

  try {
    await queryInterface.addColumn('Tenants', 'billingEmail', {
      type: DataTypes.STRING,
      allowNull: true,
    });
  } catch (err) {}

  try {
    await queryInterface.addColumn('TenantSubscriptions', 'providerSubscriptionId', {
      type: DataTypes.STRING,
      allowNull: true,
    });
  } catch (err) {}

  try {
    await queryInterface.addColumn('TenantSubscriptions', 'currentPeriodStart', {
      type: DataTypes.DATE,
      allowNull: true,
    });
  } catch (err) {}

  try {
    await queryInterface.addColumn('TenantSubscriptions', 'currentPeriodEnd', {
      type: DataTypes.DATE,
      allowNull: true,
    });
  } catch (err) {}

  try {
    await queryInterface.addColumn('TenantSubscriptions', 'cancelAtPeriodEnd', {
      type: DataTypes.BOOLEAN,
      allowNull: false,
      defaultValue: false,
    });
  } catch (err) {}

  try {
    await queryInterface.createTable('WebhookEvents', {
      eventId: {
        type: DataTypes.STRING,
        primaryKey: true,
      },
      type: {
        type: DataTypes.STRING,
        allowNull: false,
      },
      status: {
        type: DataTypes.ENUM('PENDING', 'PROCESSED', 'FAILED'),
        allowNull: false,
        defaultValue: 'PENDING',
      },
      processedAt: {
        type: DataTypes.DATE,
        allowNull: true,
      },
      createdAt: {
        type: DataTypes.DATE,
        allowNull: false,
        defaultValue: queryInterface.sequelize.fn('NOW'),
      },
      updatedAt: {
        type: DataTypes.DATE,
        allowNull: false,
        defaultValue: queryInterface.sequelize.fn('NOW'),
      }
    });
  } catch (err) {}
};

export const down = async (queryInterface, DataTypes) => {
  await queryInterface.dropTable('WebhookEvents');
  await queryInterface.removeColumn('TenantSubscriptions', 'cancelAtPeriodEnd');
  await queryInterface.removeColumn('TenantSubscriptions', 'currentPeriodEnd');
  await queryInterface.removeColumn('TenantSubscriptions', 'currentPeriodStart');
  await queryInterface.removeColumn('TenantSubscriptions', 'providerSubscriptionId');
  await queryInterface.removeColumn('Tenants', 'billingEmail');
  await queryInterface.removeColumn('Tenants', 'providerCustomerId');
};
