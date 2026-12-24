import http from './http'

export const authApi = {
  me: () => http.get('/auth/me'),
  login: (payload) => http.post('/auth/login', payload),
  register: (payload) => http.post('/auth/register', payload),
}

export const datasetApi = {
  list: (params) => http.get('/datasets', { params }),
  get: (id) => http.get(`/datasets/${id}`),
  upload: (formData, onUploadProgress) =>
    http.post('/datasets', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress,
    }),
  update: (id, payload) => http.patch(`/datasets/${id}`, payload),
  remove: (id) => http.delete(`/datasets/${id}`),
}

export const experimentApi = {
  list: (params) => http.get('/experiments', { params }),
  get: (id) => http.get(`/experiments/${id}`),
  create: (payload) => http.post('/experiments', payload),
  update: (id, payload) => http.patch(`/experiments/${id}`, payload),
  remove: (id) => http.delete(`/experiments/${id}`),
  run: (id) => http.post(`/experiments/${id}/run`),
  detections: (id, params) =>
    http.get(`/experiments/${id}/detections`, { params }),
  stats: (id) => http.get(`/experiments/${id}/stats`),
}

export const userApi = {
  list: (params) => http.get('/users', { params }),
  update: (id, payload) => http.patch(`/users/${id}`, payload),
}

export const dashboardApi = {
  overview: () => http.get('/dashboard/overview'),
}

export const systemApi = {
  config: () => http.get('/config'),
}

export const visionApi = {
  detectFrame: (formData) =>
    http.post('/vision/detect-frame', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
}
