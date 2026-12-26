import { useState } from 'react';
import { KeyboardAvoidingView, ScrollView, StyleSheet, Text, View } from 'react-native';
import { plain, ready, supabase } from './data';
import { LanguagePicker } from './LanguagePicker';
import { Button, C, F, Field, Logo, Robot, wobble } from './ui';
import { chooseLanguage, t } from './words';

export function SignIn() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');

  async function go() {
    if (busy) return;
    if (!email.trim() || !password) return setProblem(t('Type your email and password.'));
    setBusy(true);
    setProblem('');
    try {
      const { error } = await supabase.auth.signInWithPassword({ email: email.trim(), password });
      if (error) setProblem(plain(error));
    } catch (e) {
      setProblem(plain(e as Error));
    }
    setBusy(false);
  }

  return (
    <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
      <ScrollView contentContainerStyle={s.page} keyboardShouldPersistTaps="handled">
        <View style={{ alignItems: 'center', gap: 8 }}>
          <Logo />
          <Text style={s.sub}>{t('Your talks with Baxi, kept for you')}</Text>
        </View>
        <Robot width={190} asleep={!!password} />
        <View style={[wobble, s.form]}>
          <Field label={t('Email')} value={email} onChangeText={setEmail} autoCapitalize="none" autoCorrect={false} autoComplete="email"
            keyboardType="email-address" returnKeyType="next" />
          <Field label={t('Password')} value={password} onChangeText={setPassword} secureTextEntry autoCapitalize="none" autoComplete="current-password"
            returnKeyType="go" onSubmitEditing={go} />
          {!!problem && <Text style={s.problem} accessibilityRole="alert">{problem}</Text>}
          {!ready && <Text style={s.problem}>{t("This app isn't connected yet. Fill in src/settings.ts first.")}</Text>}
          <Button label={busy ? t('Signing in…') : t('Sign in')} onPress={go} disabled={busy || !ready} />
          <LanguagePicker choose={chooseLanguage} />
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  page: { flexGrow: 1, alignItems: 'center', justifyContent: 'center', gap: 18, padding: 20 },
  sub: { color: C.ink, fontSize: 17, textAlign: 'center', fontFamily: F.bold },
  form: { width: '100%', maxWidth: 420, gap: 16, padding: 18, borderWidth: 4, backgroundColor: C.paper, boxShadow: `6px 8px 0px ${C.shade}` },
  problem: { color: C.red, fontSize: 15, lineHeight: 21, fontFamily: F.bold },
});
