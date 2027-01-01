import { apiClient } from './client';

export async function getLinks(params = {}) {
  const { data } = await apiClient.get('/links', { params });
  return data;
}

export async function getLinkById(id) {
  const { data } = await apiClient.get(`/links/${encodeURIComponent(id)}`);
  return data;
}

export async function createLink(payload) {
  const { data } = await apiClient.post('/links', payload);
  return data;
}

export async function updateLink(id, payload) {
  const { data } = await apiClient.patch(`/links/${encodeURIComponent(id)}`, payload);
  return data;
}

export async function deleteLink(id) {
  const { data } = await apiClient.delete(`/links/${encodeURIComponent(id)}`);
  return data;
}

export async function checkAlias(alias) {
  const { data } = await apiClient.get('/links/check-alias', { params: { alias } });
  return data;
}
