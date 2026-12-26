// Dates and times in words, and chats sorted under Today, Yesterday and Earlier.
import type { Chat } from './data';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function clock(iso: string): string {
  const d = new Date(iso);
  return `${d.getHours() % 12 || 12}:${String(d.getMinutes()).padStart(2, '0')} ${d.getHours() < 12 ? 'AM' : 'PM'}`;
}

/** Whole days between that moment's date and today's, on this phone's calendar. */
export function daysAgo(iso: string, now = new Date()): number {
  const d = new Date(iso);
  return Math.round((Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) - Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())) / 86400000);
}

export function day(iso: string, now = new Date()): string {
  const d = new Date(iso), ago = daysAgo(iso, now);
  if (ago <= 0) return 'Today';
  if (ago === 1) return 'Yesterday';
  return `${d.getDate()} ${MONTHS[d.getMonth()]}${d.getFullYear() === now.getFullYear() ? '' : ` ${d.getFullYear()}`}`;
}

export function groups(chats: Chat[], now = new Date()): { title: string; data: Chat[] }[] {
  const out = [{ title: 'Today', data: [] as Chat[] }, { title: 'Yesterday', data: [] as Chat[] }, { title: 'Earlier', data: [] as Chat[] }];
  for (const c of chats) out[Math.min(2, Math.max(0, daysAgo(c.last_at, now)))].data.push(c);
  return out.filter((g) => g.data.length);
}
