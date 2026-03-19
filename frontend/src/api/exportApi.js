import request from './request'

export function getExportHierarchyUrl(year, group1Id) {
  const params = new URLSearchParams({ year })
  if (group1Id) params.append('group1_id', group1Id)
  return `/api/export/hierarchy?${params.toString()}`
}

export function getExportHierarchyJsonUrl(year, group1Id) {
  const params = new URLSearchParams({ year })
  if (group1Id) params.append('group1_id', group1Id)
  return `/api/export/hierarchy/json?${params.toString()}`
}

/** 按企业维度导出（管理+产权在一行，列与手工填报模板一致） */
export function getExportHierarchyManualFormatUrl(year, group1Id) {
  const params = new URLSearchParams({ year })
  if (group1Id) params.append('group1_id', group1Id)
  return `/api/export/hierarchy/manual-format?${params.toString()}`
}

export function getTemplateManualUrl() {
  return '/api/export/template/manual'
}
