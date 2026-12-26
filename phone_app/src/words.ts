// The app's own words in every language Baxi speaks. words.json is made by translate_screens.py. A missing word shows in English.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSyncExternalStore } from 'react';
import made from './words.json';

/** [code, its own name, its English name] */
export const LANGUAGES: [string, string, string][] = [
  ['en-IN', 'English', ''], ['as-IN', 'অসমীয়া', 'Assamese'], ['bn-IN', 'বাংলা', 'Bengali'], ['brx-IN', 'बड़ो', 'Bodo'], ['doi-IN', 'डोगरी', 'Dogri'],
  ['gu-IN', 'ગુજરાતી', 'Gujarati'], ['hi-IN', 'हिंदी', 'Hindi'], ['kn-IN', 'ಕನ್ನಡ', 'Kannada'], ['ks-IN', 'کٲشُر', 'Kashmiri'], ['kok-IN', 'कोंकणी', 'Konkani'],
  ['mai-IN', 'मैथिली', 'Maithili'], ['ml-IN', 'മലയാളം', 'Malayalam'], ['mni-IN', 'ꯃꯤꯇꯩꯂꯣꯟ', 'Manipuri'], ['mr-IN', 'मराठी', 'Marathi'], ['ne-IN', 'नेपाली', 'Nepali'],
  ['od-IN', 'ଓଡ଼ିଆ', 'Odia'], ['pa-IN', 'ਪੰਜਾਬੀ', 'Punjabi'], ['sa-IN', 'संस्कृतम्', 'Sanskrit'], ['sat-IN', 'ᱥᱟᱱᱛᱟᱲᱤ', 'Santali'], ['sd-IN', 'सिन्धी', 'Sindhi'],
  ['ta-IN', 'தமிழ்', 'Tamil'], ['te-IN', 'తెలుగు', 'Telugu'], ['ur-IN', 'اردو', 'Urdu'],
];
const words = made as Record<string, Record<string, string>>;
const KEY = 'baxi-language';
let shown = 'en-IN';
const watching = new Set<() => void>();

function show(code: string) {
  if (code === shown || !LANGUAGES.some(([c]) => c === code)) return;
  shown = code;
  watching.forEach((tell) => tell());
}

/** The language on screen now. The component that calls this is drawn again when it changes. */
export function useLanguage(): string {
  return useSyncExternalStore((tell) => { watching.add(tell); return () => { watching.delete(tell); }; }, () => shown, () => shown);
}

/** The one chosen last time on this phone. */
export async function lastLanguage() {
  try { show((await AsyncStorage.getItem(KEY)) ?? shown); } catch { /* English, then */ }
}

export function chooseLanguage(code: string) {
  show(code);
  AsyncStorage.setItem(KEY, code).catch(() => {});
}

export function t(english: string, values: Record<string, string | number> = {}): string {
  return (words[shown]?.[english] ?? english).replace(/\{(\w+)\}/g, (all, name) => String(values[name] ?? all));
}
