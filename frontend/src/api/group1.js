import request from './request'

export function getGroup1List(year) {
  return request.get('/group1', { params: { year } })
}

export function getGroup1Years() {
  return request.get('/group1/years')
}

export function createGroup1(data) {
  return request.post('/group1', data)
}

export function updateGroup1(uuid, data) {
  return request.put(`/group1/${uuid}`, data)
}

export function deleteGroup1(uuid) {
  return request.delete(`/group1/${uuid}`)
}

export function copyFromYear(fromYear, toYear) {
  return request.post('/group1/copy-from-year', {}, { params: { from_year: fromYear, to_year: toYear } })
}

export function getRegulators() {
  return request.get('/group1/regulators')
}
