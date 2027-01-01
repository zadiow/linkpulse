const RAW_PUBLIC_BASE = (import.meta.env.VITE_PUBLIC_BASE_URL || 'https://lpul.se').replace(/\/$/, '');

export const PUBLIC_BASE_URL = RAW_PUBLIC_BASE;
export const SHORT_DOMAIN = RAW_PUBLIC_BASE.replace(/^https?:\/\//, '');

export function formatShortUrl(alias) {
  return `${SHORT_DOMAIN}/${alias}`;
}

export function formatFullShortUrl(alias) {
  return `${PUBLIC_BASE_URL}/${alias}`;
}

export function formatDate(iso) {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export function formatRelativeTime(iso) {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '—';

  const diffSeconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  if (diffSeconds < 60) return `${diffSeconds}s ago`;
  const diffMinutes = Math.floor(diffSeconds / 60);
  if (diffMinutes < 60) return `${diffMinutes}m ago`;
  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) return `${diffHours}h ago`;
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays < 30) return `${diffDays}d ago`;
  return formatDate(iso);
}

export function truncateText(str, maxLength = 42) {
  if (!str) return '';
  return str.length > maxLength ? `${str.slice(0, maxLength)}…` : str;
}

export function formatNumber(num) {
  return new Intl.NumberFormat('en-US').format(Number(num) || 0);
}
