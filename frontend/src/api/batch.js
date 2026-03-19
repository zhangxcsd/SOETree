import request from './request'

export function runBatch(statYear) {
  return request.post('/batch/run', null, { params: { stat_year: statYear } })
}

export function getBatchLog(limit = 20) {
  return request.get('/batch/log', { params: { limit } })
}
