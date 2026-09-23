import { DataTypes } from 'sequelize';

export const up = async (queryInterface, Sequelize) => {
  await queryInterface.addColumn('Users', 'failedLoginAttempts', {
    type: Sequelize.INTEGER,
    allowNull: false,
    defaultValue: 0,
  });

  await queryInterface.addColumn('Users', 'lockedUntil', {
    type: Sequelize.DATE,
    allowNull: true,
  });
};

export const down = async (queryInterface, Sequelize) => {
  await queryInterface.removeColumn('Users', 'failedLoginAttempts');
  await queryInterface.removeColumn('Users', 'lockedUntil');
};
