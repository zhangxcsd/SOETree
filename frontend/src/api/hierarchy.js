import request from './request'

export function getHierarchyList(params) {
  return request.get('/hierarchy', { params })
}

export function getHierarchyStats(params) {
  return request.get('/hierarchy/stats', { params })
}

export function updateHierarchy(uuid, data) {
  return request.put(`/hierarchy/${uuid}`, data)
}

export function searchParent(year, keyword) {
  return request.get('/hierarchy/search-parent', { params: { year, keyword } })
}

export function updateSort(items) {
  return request.put('/hierarchy/sort', { items })
}

export function batchVerify(uuids) {
  return request.post('/hierarchy/batch-verify', { hier_uuids: uuids })
}

export function batchUnverify(uuids) {
  return request.post('/hierarchy/batch-unverify', { hier_uuids: uuids })
}

export function batchDelete(uuids) {
  return request.post('/hierarchy/batch-delete', { hier_uuids: uuids })
}

/** 从产权表同步企业产权级次、企业管理级次到层级表（按 entity_id+年度 匹配） */
export function syncLevelsFromEquity(statYear) {
  return request.post('/hierarchy/sync-levels-from-equity', null, { params: { stat_year: statYear } })
}

/** 手工在线填报：直接在层级表新增/更新手工来源企业 */
export function createManualHierarchy(data) {
  return request.post('/hierarchy/manual', data)
}

/** 从上一年度复制核定主业到本年度（仅填充当前为空的主业） */
export function importMainBusinessFromPrev(year, group1Id) {
  return request.post('/hierarchy/import-main-business-from-prev', null, {
    params: { year, group1_id: group1Id || undefined }
  })
}

/** 按产权上级补管理上级：仅补 3 级及以上且当前管理上级为空的企业 */
export function importMgmtFromInvestParent(year, group1Id) {
  return request.post('/hierarchy/import-mgmt-from-invest-parent', null, {
    params: { year, group1_id: group1Id || undefined }
  })
}
