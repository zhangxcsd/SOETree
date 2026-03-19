import request from './request'

/** 企业名称/代码输入联想，返回候选列表 */
export function getEntitySuggest(keyword, group1Id = null) {
  if (!keyword || !String(keyword).trim()) return Promise.resolve([])
  const params = { keyword: String(keyword).trim() }
  if (group1Id) params.group1_id = group1Id
  return request.get('/history/entity-suggest', { params })
}

export function getEntityHistory(keyword, group1Id = null, entityId = null) {
  const params = {}
  if (entityId) params.entity_id = entityId
  else if (keyword) params.keyword = keyword
  if (group1Id) params.group1_id = group1Id
  return request.get('/history/entity', { params })
}

export function getGroupHistory(group1Id, yearFrom, yearTo) {
  return request.get('/history/group', { params: { group1_id: group1Id, year_from: yearFrom, year_to: yearTo } })
}

export function getGroupChange(group1Id, yearFrom, yearTo) {
  return request.get('/history/group-change', { params: { group1_id: group1Id, year_from: yearFrom, year_to: yearTo } })
}
