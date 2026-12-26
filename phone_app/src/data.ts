// Everything the app reads and changes online. Supabase only ever hands over the rows of whoever is signed in.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { createClient } from '@supabase/supabase-js';
import { AppState, Platform } from 'react-native';
import { SUPABASE_PUBLISHABLE_KEY, SUPABASE_URL } from './settings';
import { t } from './words';

const url = process.env.EXPO_PUBLIC_TEST_URL || SUPABASE_URL; // the test address is only for tests/fake_supabase.mjs
export const ready = !url.includes('YOUR-PROJECT') && (!SUPABASE_PUBLISHABLE_KEY.includes('YOUR-KEY') || url !== SUPABASE_URL);

export const supabase = createClient(ready ? url : 'https://not-set-up.invalid', SUPABASE_PUBLISHABLE_KEY, {
  auth: {
    ...(Platform.OS !== 'web' ? { storage: AsyncStorage } : {}),
    autoRefreshToken: true,
    persistSession: true,
    detectSessionInUrl: false,
  },
});

if (Platform.OS !== 'web') {
  AppState.addEventListener('change', (state) => {
    if (state === 'active') supabase.auth.startAutoRefresh();
    else supabase.auth.stopAutoRefresh();
  });
}

export type Chat = { id: string; title: string; started_at: string; last_at: string };
export type Message = { id: string; role: 'you' | 'baxi'; body: string; said_at: string };
export type Profile = {
  baxi_name: string; name: string; age: number | null; what_i_do: string; working_on: string; about: string; save_chats: boolean; language?: string;
};

const PAGE = 1000; // Supabase hands over at most this many rows at a time

/** What went wrong, in plain words. */
export function plain(error: { message?: string; code?: string; status?: number } | null | undefined): string {
  const text = `${error?.code ?? ''} ${error?.message ?? ''}`.toLowerCase();
  if (text.includes('invalid_credentials') || text.includes('invalid login')) return t("That email and password don't match.");
  if (text.includes('network') || text.includes('fetch')) return t("I can't reach the internet. Check your connection.");
  if (text.includes('rate')) return t('Too many tries. Wait a minute and try again.');
  if (text.includes('same_password')) return t('That is already your password.');
  if (text.includes('weak_password')) return t('Choose a longer, harder password.');
  if (text.includes('reauthentication')) return t('Sign out, sign in again, then change it.');
  return t('Something went wrong. Try again in a moment.');
}

export async function chats(person: string, most = PAGE): Promise<Chat[]> {
  const { data, error } = await supabase.from('sessions').select('id,title,started_at,last_at')
    .eq('person', person).order('last_at', { ascending: false }).limit(most);
  if (error) throw error;
  return data as Chat[];
}

/** The newest words of one chat, oldest first. */
export async function lastWords(session: string, most: number): Promise<Message[]> {
  const { data, error } = await supabase.from('messages').select('id,role,body,said_at')
    .eq('session_id', session).order('said_at', { ascending: false }).order('id', { ascending: false }).limit(most);
  if (error) throw error;
  return (data as Message[]).reverse();
}

export async function messages(session: string): Promise<Message[]> {
  const all: Message[] = [];
  for (;;) {
    const { data, error } = await supabase.from('messages').select('id,role,body,said_at')
      .eq('session_id', session).order('said_at').order('id').range(all.length, all.length + PAGE - 1);
    if (error) throw error;
    all.push(...(data as Message[]));
    if (data.length < PAGE) return all;
  }
}

export async function deleteChat(id: string) {
  const { error } = await supabase.from('sessions').delete().eq('id', id);
  if (error) throw error;
}

export async function deleteAllChats(person: string) {
  const { error } = await supabase.from('sessions').delete().eq('person', person);
  if (error) throw error;
}

export async function profile(person: string): Promise<Profile | null> {
  const { data, error } = await supabase.from('profiles')
    .select('*').eq('id', person).limit(1);        // *, so an older database without the language still works
  if (error) throw error;
  return (data[0] as Profile) ?? null;
}

export async function saveProfile(person: string, p: Partial<Omit<Profile, 'baxi_name'>>) {
  const { error } = await supabase.from('profiles').update(p).eq('id', person);
  if (error) throw error;
}
