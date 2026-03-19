import request from './request'

export function getInvestTree(year, group1Id) {
  return request.get('/tree/invest', { params: { year, group1_id: group1Id } })
}

export function getMgmtTree(year, group1Id) {
  return request.get('/tree/mgmt', { params: { year, group1_id: group1Id } })
}
