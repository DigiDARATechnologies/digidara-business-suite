export const requireStudentsModule = (req, res, next) => {
  if (!req.tenant?.studentsModuleEnabled) {
    return res.status(403).json({
      code: 'STUDENTS_MODULE_DISABLED',
      message: 'The Students module is disabled for this organization. An organization administrator can enable it in Settings → Modules.',
    });
  }
  return next();
};
