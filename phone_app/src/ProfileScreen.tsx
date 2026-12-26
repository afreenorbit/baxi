import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';
import { deleteAllChats, plain, profile, saveProfile, supabase, type Profile } from './data';
import { LanguagePicker } from './LanguagePicker';
import { ask, Button, C, F, Field } from './ui';
import { chooseLanguage, t } from './words';

type Note = { text: string; bad?: boolean } | null;

export function ProfileScreen({ me, email }: { me: string; email: string }) {
  const [p, setP] = useState<Profile | null>(null);
  const [age, setAge] = useState('');
  const [state, setState] = useState<'loading' | 'missing' | 'failed' | 'ok'>('loading');
  const [note, setNote] = useState<Note>(null);
  const [busy, setBusy] = useState(false);
  const [changing, setChanging] = useState(false);
  const [password, setPassword] = useState('');

  const load = useCallback(async () => {
    setState('loading');
    try {
      const found = await profile(me);
      setP(found);
      if (found?.language) chooseLanguage(found.language);
      setAge(found?.age ? String(found.age) : '');
      setState(found ? 'ok' : 'missing');
    } catch (e) {
      setNote({ text: plain(e as Error), bad: true });
      setState('failed');
    }
  }, [me]);
  useEffect(() => { load(); }, [load]);

  /** Runs one change and says honestly whether it worked. */
  async function run(job: () => Promise<void>, done: string): Promise<boolean> {
    setBusy(true);
    setNote(null);
    try {
      await job();
      setNote({ text: done });
      return true;
    } catch (e) {
      setNote({ text: plain(e as Error), bad: true });
      return false;
    } finally {
      setBusy(false);
    }
  }

  const signOut = <Button kind="plain" label={t('Sign out')} onPress={() => { supabase.auth.signOut({ scope: 'local' }); }} />;

  if (state === 'loading') return <View style={s.middle}><ActivityIndicator color={C.ink} size="large" /></View>;
  if (!p) {
    return (
      <View style={s.middle}>
        <Text style={s.words}>{state === 'missing' ? t("Baxi doesn't know this login yet. Run people.sql in Supabase for it.") : note?.text}</Text>
        {state === 'failed' && <Button label={t('Try again')} onPress={load} />}
        {signOut}
      </View>
    );
  }

  const change = (part: Partial<Profile>) => { setP({ ...p, ...part }); setNote(null); };
  const save = () => {
    const years = age.trim() ? Number(age) : null;
    if (years !== null && !(Number.isInteger(years) && years >= 5 && years <= 120)) return setNote({ text: t('Age should be a number, like 20.'), bad: true });
    run(() => saveProfile(me, {
      name: p.name.trim(), age: years, what_i_do: p.what_i_do.trim(), working_on: p.working_on.trim(), about: p.about.trim(),
    }), t('Saved. Baxi will know in a few minutes.'));
  };
  const language = (code: string) => {
    chooseLanguage(code);
    run(() => saveProfile(me, { language: code }), t('Saved. Baxi will know in a few minutes.'));
  };
  const saveChats = async (on: boolean) => {
    setP({ ...p, save_chats: on });
    if (!await run(() => saveProfile(me, { save_chats: on }), on ? t('New chats will be saved.') : t('New chats will not be saved. Old ones stay until you delete them.'))) {
      setP((now) => now && { ...now, save_chats: !on });
    }
  };
  const newPassword = async () => {
    if (password.length < 8) return setNote({ text: t('Use at least 8 characters.'), bad: true });
    const ok = await run(async () => {
      const { error } = await supabase.auth.updateUser({ password });
      if (error) throw error;
    }, t('Your password is changed.'));
    if (ok) { setPassword(''); setChanging(false); }
  };

  return (
    <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
      <ScrollView contentContainerStyle={s.page} keyboardShouldPersistTaps="handled">
        <Text style={s.email}>{email}</Text>
        <View style={{ gap: 6 }}>
          <Text style={s.words}>{t('Language')}</Text>
          <LanguagePicker choose={language} />
          <Text style={s.small}>{t('The app changes now. Baxi speaks it too, in a few minutes.')}</Text>
        </View>
        <Field label={t('Name')} value={p.name} maxLength={60} onChangeText={(name) => change({ name })} />
        <Field label={t('Age')} value={age} maxLength={3} keyboardType="number-pad" onChangeText={(x) => { setAge(x); setNote(null); }} />
        <Field label={t('What I do')} hint={t('Student, branch, year')} value={p.what_i_do} maxLength={200} onChangeText={(what_i_do) => change({ what_i_do })} />
        <Field label={t("What I'm working on")} hint={t('Exams, a project, a habit')} value={p.working_on} maxLength={500} multiline
          onChangeText={(working_on) => change({ working_on })} />
        <Field label={t('What Baxi should know about me')} hint={t('I study best at night')} value={p.about} maxLength={1000} multiline
          onChangeText={(about) => change({ about })} />
        <Text style={s.small}>{t('Baxi reads this so it can talk to you better. It goes to Sarvam along with what you say.')}</Text>
        {note && <Text style={[s.note, note.bad && { color: C.red }]} accessibilityRole="alert">{note.text}</Text>}
        <Button label={busy ? t('One moment…') : t('Save profile')} disabled={busy} onPress={save} />

        <View style={s.line} />
        <View style={s.switch}>
          <View style={{ flex: 1 }}>
            <Text style={s.words}>{t('Save my chats')}</Text>
            <Text style={s.small}>{t('Whoever owns the Supabase account can open saved chats there.')}</Text>
          </View>
          <Switch accessibilityLabel={t('Save my chats')} value={p.save_chats} disabled={busy} onValueChange={saveChats}
            trackColor={{ true: C.green, false: C.muted }} thumbColor={C.paper} />
        </View>

        {changing && (
          <Field label={t('New password')} value={password} onChangeText={setPassword} secureTextEntry autoCapitalize="none" autoComplete="new-password" />
        )}
        <Button kind="plain" disabled={busy} label={changing ? t('Save new password') : t('Change password')} onPress={() => (changing ? newPassword() : setChanging(true))} />
        {signOut}
        <Button kind="danger" disabled={busy} label={t('Delete all my chats')} onPress={() => ask(t('Delete all your chats?'), t('They will be gone for good.'), t('Delete all'),
          () => run(() => deleteAllChats(me), t('All your chats are deleted.')))} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  page: { padding: 18, gap: 16, paddingBottom: 32, width: '100%', maxWidth: 560, alignSelf: 'center' },
  middle: { flex: 1, justifyContent: 'center', padding: 24, gap: 16 },
  email: { color: C.muted, fontSize: 15, fontFamily: F.body },
  words: { color: C.ink, fontSize: 17, lineHeight: 24, fontFamily: F.bold },
  small: { color: C.muted, fontSize: 14, lineHeight: 20, fontFamily: F.body },
  note: { color: C.green, fontSize: 16, lineHeight: 22, fontFamily: F.bold },
  line: { height: 3, borderRadius: 2, backgroundColor: C.faint, marginVertical: 4 },
  switch: { flexDirection: 'row', alignItems: 'center', gap: 16 },
});
