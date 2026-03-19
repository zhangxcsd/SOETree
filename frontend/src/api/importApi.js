import request from './request'

export function getManualTemplate() {
  return '/api/export/template/manual'
}

export function importEquity(file, statYear) {
  const form = new FormData()
  form.append('file', file)
  form.append('stat_year', statYear)
  return request.post('/import/equity', form)
}

export function importLimitedPartnership(file, statYear) {
  const form = new FormData()
  form.append('file', file)
  form.append('stat_year', statYear)
  return request.post('/import/limited-partnership', form)
}

export function importManual(file, statYear) {
  const form = new FormData()
  form.append('file', file)
  form.append('stat_year', statYear)
  return request.post('/import/manual', form)
}

export function previewManualImport(file, statYear) {
  const form = new FormData()
  form.append('file', file)
  form.append('stat_year', statYear)
  return request.post('/import/manual/preview', form)
}

export function getImportLog(params) {
  return request.get('/import/log', { params })
}

export function clearEquityByYear(statYear) {
  return request.post('/import/clear-equity', null, { params: { stat_year: statYear } })
}
