import { apiClient } from './client';

export async function getSummary({ range = '7d', linkId } = {}) {
  const params = { range };
  if (linkId) params.link_id = linkId;
  const { data } = await apiClient.get('/analytics/summary', { params });
  return data;
}

export async function getTimeseries({ range = '7d', groupBy = 'day', linkId } = {}) {
  const params = { range, group_by: groupBy };
  if (linkId) params.link_id = linkId;
  const { data } = await apiClient.get('/analytics/timeseries', { params });
  return data;
}

export async function getBreakdown({ dimension, range = '7d', linkId } = {}) {
  const params = { dimension, range };
  if (linkId) params.link_id = linkId;
  const { data } = await apiClient.get('/analytics/breakdown', { params });
  return data;
}

export async function getTopLinks({ range = '7d' } = {}) {
  const { data } = await apiClient.get('/analytics/top-links', { params: { range } });
  return data;
}

export async function getRecentClicks({ limit = 10, linkId } = {}) {
  const params = { limit };
  if (linkId) params.link_id = linkId;
  const { data } = await apiClient.get('/analytics/recent-clicks', { params });
  return data;
}
