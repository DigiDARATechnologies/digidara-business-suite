export default {
  up: async (queryInterface, Sequelize) => {
    await queryInterface.createTable('InvoiceSettings', {
      id: {
        allowNull: false,
        autoIncrement: true,
        primaryKey: true,
        type: Sequelize.INTEGER
      },
      tenantId: {
        type: Sequelize.INTEGER,
        allowNull: false,
        references: { model: 'Tenants', key: 'id' },
        onUpdate: 'CASCADE',
        onDelete: 'CASCADE'
      },
      prefix: {
        type: Sequelize.STRING,
        allowNull: false,
        defaultValue: 'INV'
      },
      paymentTerms: {
        type: Sequelize.STRING,
        allowNull: false,
        defaultValue: '30'
      },
      currency: {
        type: Sequelize.STRING,
        allowNull: false,
        defaultValue: 'INR'
      },
      footerNotes: {
        type: Sequelize.TEXT,
        allowNull: true,
        defaultValue: 'Thank you for your business. Please pay within the due date.'
      },
      createdAt: {
        allowNull: false,
        type: Sequelize.DATE
      },
      updatedAt: {
        allowNull: false,
        type: Sequelize.DATE
      }
    });
  },
  down: async (queryInterface, Sequelize) => {
    await queryInterface.dropTable('InvoiceSettings');
  }
};
