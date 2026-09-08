export async function up(queryInterface, Sequelize) {
  const users = await queryInterface.describeTable('Users');
  if (!users.status) await queryInterface.addColumn('Users', 'status', { type: Sequelize.ENUM('Active', 'Disabled'), allowNull: false, defaultValue: 'Active' });
  const tables = (await queryInterface.showAllTables()).map(String).map((name) => name.toLowerCase());
  if (!tables.includes('auditlogs')) await queryInterface.createTable('AuditLogs', {
    id: { type: Sequelize.BIGINT, autoIncrement: true, primaryKey: true },
    actorUserId: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' },
    actorUsername: { type: Sequelize.STRING, allowNull: true }, actorRole: { type: Sequelize.STRING, allowNull: true },
    action: { type: Sequelize.STRING(80), allowNull: false }, entityType: { type: Sequelize.STRING(80), allowNull: false }, entityId: { type: Sequelize.STRING, allowNull: true },
    description: { type: Sequelize.STRING(500), allowNull: false }, beforeData: { type: Sequelize.JSON, allowNull: true }, afterData: { type: Sequelize.JSON, allowNull: true }, metadata: { type: Sequelize.JSON, allowNull: true },
    ipAddress: { type: Sequelize.STRING(64), allowNull: true }, userAgent: { type: Sequelize.STRING(500), allowNull: true }, requestId: { type: Sequelize.UUID, allowNull: true },
    createdAt: { type: Sequelize.DATE, allowNull: false }, updatedAt: { type: Sequelize.DATE, allowNull: false },
  });
  if (!tables.includes('sessions')) await queryInterface.createTable('Sessions', {
    id: { type: Sequelize.UUID, primaryKey: true, defaultValue: Sequelize.UUIDV4 },
    userId: { type: Sequelize.INTEGER, allowNull: false, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'RESTRICT' },
    sessionTokenHash: { type: Sequelize.STRING(64), allowNull: true }, expiresAt: { type: Sequelize.DATE, allowNull: false }, revokedAt: { type: Sequelize.DATE, allowNull: true },
    ipAddress: { type: Sequelize.STRING(64), allowNull: true }, userAgent: { type: Sequelize.STRING(500), allowNull: true }, lastSeenAt: { type: Sequelize.DATE, allowNull: false },
    createdAt: { type: Sequelize.DATE, allowNull: false }, updatedAt: { type: Sequelize.DATE, allowNull: false },
  });
  const indexes = [
    ['AuditLogs', ['actorUserId'], 'audit_actor_idx'], ['AuditLogs', ['action'], 'audit_action_idx'], ['AuditLogs', ['entityType', 'entityId'], 'audit_entity_idx'], ['AuditLogs', ['createdAt'], 'audit_created_idx'],
    ['Sessions', ['userId'], 'sessions_user_idx'], ['Sessions', ['expiresAt'], 'sessions_expires_idx'], ['Sessions', ['revokedAt'], 'sessions_revoked_idx'],
  ];
  for (const [table, fields, name] of indexes) {
    const existing = await queryInterface.showIndex(table);
    if (!existing.some((index) => index.name === name)) await queryInterface.addIndex(table, fields, { name });
  }
}

export async function down(queryInterface) {
  const tables = (await queryInterface.showAllTables()).map(String).map((name) => name.toLowerCase());
  if (tables.includes('sessions')) await queryInterface.dropTable('Sessions');
  if (tables.includes('auditlogs')) await queryInterface.dropTable('AuditLogs');
  const users = await queryInterface.describeTable('Users');
  if (users.status) await queryInterface.removeColumn('Users', 'status');
}
