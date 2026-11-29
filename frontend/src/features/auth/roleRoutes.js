export const roleRoutes = {
  system_admin: { path: '/dashboard/university-management', label: 'University Management' },
  department_admin: { path: '/dashboard/department-head', label: 'Department Head' },
  student_support_officer: { path: '/dashboard/administrator', label: 'Administrator' },
  lecturer: { path: '/dashboard/lecturer', label: 'Lecturer' },
  student: { path: '/dashboard/student', label: 'Student' },
}

export const rolePriority = Object.keys(roleRoutes)

export function dashboardForUser(user) {
  const codes = user?.roles?.map((role) => role.role_code) || []
  const roleCode = rolePriority.find((code) => codes.includes(code))
  return roleCode ? { roleCode, ...roleRoutes[roleCode] } : null
}
