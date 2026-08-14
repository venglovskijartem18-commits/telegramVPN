import axios from 'axios';

const api = axios.create({ baseURL: '/api/v1' });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export const auth = {
  login: (email: string, password: string) =>
    api.post('/auth/login', { email, password }).then((r) => r.data),
  me: () => api.get('/auth/me').then((r) => r.data),
};

export const admin = {
  stats: () => api.get('/admin/stats').then((r) => r.data),
  users: (skip = 0) => api.get(`/admin/users?skip=${skip}`).then((r) => r.data),
  blockUser: (id: number) => api.post(`/admin/users/${id}/block`),
  unblockUser: (id: number) => api.post(`/admin/users/${id}/unblock`),
  servers: () => api.get('/admin/servers').then((r) => r.data),
  createServer: (data: object) => api.post('/admin/servers', data).then((r) => r.data),
  deleteServer: (id: number) => api.delete(`/admin/servers/${id}`),
  audit: () => api.get('/admin/audit').then((r) => r.data),
  support: () => api.get('/admin/support').then((r) => r.data),
  promo: () => api.get('/admin/promo').then((r) => r.data),
  createPromo: (data: object) => api.post('/admin/promo', data).then((r) => r.data),
};

export default api;
