'use strict';

export const up = async (queryInterface, Sequelize) => {
    const tableInfo = await queryInterface.describeTable('Clients');
    
    if (!tableInfo.phone) {
      await queryInterface.addColumn('Clients', 'phone', {
        type: Sequelize.STRING,
        allowNull: true,
      });
    }
    
    if (!tableInfo.address) {
      await queryInterface.addColumn('Clients', 'address', {
        type: Sequelize.STRING,
        allowNull: true,
      });
    }
  };

export const down = async (queryInterface, Sequelize) => {
    const tableInfo = await queryInterface.describeTable('Clients');
    
    if (tableInfo.phone) {
      await queryInterface.removeColumn('Clients', 'phone');
    }
    
    if (tableInfo.address) {
      await queryInterface.removeColumn('Clients', 'address');
    }
  };
