// Baxi's phone app: sign in, then Baxi's page, your chats and your profile. One small file decides which screen is showing.
import type { Session } from '@supabase/supabase-js';
import { useFonts } from 'expo-font';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { BackHandler, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { BaxiPage } from './src/BaxiPage';
import { Chats } from './src/Chats';
import { supabase, type Chat } from './src/data';
import { OneChat } from './src/OneChat';
import { ProfileScreen } from './src/ProfileScreen';
import { SignIn } from './src/SignIn';
import { C, F, Face, FONTS, Robot } from './src/ui';
import { lastLanguage, t, useLanguage } from './src/words';

const TABS = { baxi: () => 'Baxi', chats: () => t('Chats'), profile: () => t('Profile') };
type Tab = keyof typeof TABS;

export default function App() {
  useLanguage();                                           // the whole app is drawn again in the new language
  useEffect(() => { lastLanguage(); }, []);
  return (
    <SafeAreaProvider>
      <StatusBar style="dark" />
      <SafeAreaView style={s.app}><Screens /></SafeAreaView>
    </SafeAreaProvider>
  );
}

function Screens() {
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  useEffect(() => {
    const { data } = supabase.auth.onAuthStateChange((_, now) => setSession(now));      // also tells us at the start who is signed in
    return () => data.subscription.unsubscribe();
  }, []);
  const [lettering, noLettering] = useFonts(FONTS);        // without it the app still works, in the phone's own font
  if (session === undefined || !(lettering || noLettering)) return <View style={s.middle}><Robot /></View>;
  // The key throws everything on screen away when someone else signs in.
  return session ? <Home key={session.user.id} me={session.user.id} email={session.user.email ?? ''} /> : <SignIn />;
}

function Home({ me, email }: { me: string; email: string }) {
  const [tab, setTab] = useState<Tab>('baxi');
  const [chat, setChat] = useState<Chat | null>(null);

  useEffect(() => {                                        // Android's back button
    const back = BackHandler.addEventListener('hardwareBackPress', () => {
      if (chat) { setChat(null); return true; }
      if (tab !== 'baxi') { setTab('baxi'); return true; }
      return false;
    });
    return () => back.remove();
  }, [chat, tab]);

  if (chat) {
    return (
      <>
        <View style={s.top}>
          <Pressable onPress={() => setChat(null)} accessibilityRole="button" accessibilityLabel={t('Back')} style={s.back}>
            <Text style={s.arrow}>‹</Text>
          </Pressable>
          <Text style={s.chatTitle} numberOfLines={1} accessibilityRole="header">{chat.title}</Text>
        </View>
        <View style={[s.sheet, s.last]}><OneChat chat={chat} /></View>
      </>
    );
  }
  return (
    <>
      {tab === 'baxi' ? <BaxiPage me={me} open={setChat} all={() => setTab('chats')} /> : (
        <>
          <View style={[s.top, { paddingHorizontal: 20 }]}>
            <Text style={s.title} accessibilityRole="header">{TABS[tab]()}</Text>
            <Face />
          </View>
          <View style={s.sheet}>{tab === 'chats' ? <Chats me={me} open={setChat} /> : <ProfileScreen me={me} email={email} />}</View>
        </>
      )}
      <View style={s.tabs} accessibilityRole="tablist">
        {(Object.keys(TABS) as Tab[]).map((one) => (
          <Pressable key={one} onPress={() => setTab(one)} accessibilityRole="tab" accessibilityState={{ selected: tab === one }} style={[s.tab, tab === one && s.here]}>
            <Text style={s.tabText}>{TABS[one]()}</Text>
          </Pressable>
        ))}
      </View>
    </>
  );
}

const s = StyleSheet.create({
  app: { flex: 1, backgroundColor: C.desk },
  middle: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  top: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 68 },
  title: { flex: 1, color: C.ink, fontSize: 32, fontFamily: F.bold },
  chatTitle: { flex: 1, color: C.ink, fontSize: 20, fontFamily: F.bold, paddingRight: 20 },
  back: { width: 56, height: 56, alignItems: 'center', justifyContent: 'center' },
  arrow: { color: C.ink, fontSize: 40, lineHeight: 44, fontFamily: F.bold },
  sheet: {
    flex: 1, marginHorizontal: 10, overflow: 'hidden', backgroundColor: C.paper, borderColor: C.ink, borderWidth: 4,
    borderTopLeftRadius: 24, borderTopRightRadius: 32, borderBottomRightRadius: 22, borderBottomLeftRadius: 30,
  },
  last: { marginBottom: 10 },
  tabs: { flexDirection: 'row', gap: 10, paddingHorizontal: 10, paddingVertical: 10 },
  tab: { flex: 1, minHeight: 50, alignItems: 'center', justifyContent: 'center', borderWidth: 3, borderColor: 'transparent', borderRadius: 18 },
  here: { backgroundColor: C.yellow, borderColor: C.ink },
  tabText: { color: C.ink, fontSize: 17, fontFamily: F.bold },
});
