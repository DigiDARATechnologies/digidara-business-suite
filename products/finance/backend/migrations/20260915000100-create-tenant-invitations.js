const hasTable = async (qi, name) => (await qi.showAllTables()).map(String).some((t) => t.toLowerCase() === name.toLowerCase());

export const up = async (qi, DataTypes) => {
  if (!await hasTable(qi, 'TenantInvitations')) {
    await qi.createTable('TenantInvitations', {
      id: {
        type: DataTypes.INTEGER,
        autoIncrement: true,
        primaryKey: true,
      },
      tenantId: {
        type: DataTypes.INTEGER,
        allowNull: false,
        references: {
          model: 'Tenants',
          key: 'id',
        },
        onUpdate: 'CASCADE',
        onDelete: 'CASCADE',
      },
      email: {
        type: DataTypes.STRING,
        allowNull: false,
      },
      role: {
        type: DataTypes.STRING,
        allowNull: false,
        defaultValue: 'User',
      },
      tokenHash: {
        type: DataTypes.STRING,
        allowNull: false,
      },
      expiresAt: {
        type: DataTypes.DATE,
        allowNull: false,
      },
      acceptedAt: {
        type: DataTypes.DATE,
        allowNull: true,
      },
      revokedAt: {
        type: DataTypes.DATE,
        allowNull: true,
      },
      invitedBy: {
        type: DataTypes.INTEGER,
        allowNull: false,
        references: {
          model: 'Users',
          key: 'id',
        },
        onUpdate: 'CASCADE',
        onDelete: 'CASCADE',
      },
      createdAt: {
        type: DataTypes.DATE,
        allowNull: false,
      },
      updatedAt: {
        type: DataTypes.DATE,
        allowNull: false,
      },
    });

    await qi.addIndex('TenantInvitations', ['tenantId', 'email'], { name: 'tenant_invitations_tenant_email_idx' });
    await qi.addIndex('TenantInvitations', ['tokenHash'], { unique: true, name: 'tenant_invitations_token_hash_unique' });
  }
};

export const down = async (qi) => {
  if (await hasTable(qi, 'TenantInvitations')) {
    await qi.dropTable('TenantInvitations');
  }
};
