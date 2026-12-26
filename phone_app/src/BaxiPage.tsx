// The first page: Baxi's laptop page on a phone. The robot, a hello, and the talk you are having at your desk, as it happens.
import { useState } from 'react';
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { chats, lastWords, profile, type Chat } from './data';
import { Bubble, C, F, Logo, Robot, wobble } from './ui';
import { useLive } from './useLive';
import { clock, day, daysAgo } from './when';
import { t } from './words';

const when = (chat: Chat) => (daysAgo(chat.last_at) < 1 ? clock(chat.last_at) : day(chat.last_at));

async function load(me: string) {
  const [who, recent] = await Promise.all([profile(me), chats(me, 4)]);
  return { name: who?.name || who?.baxi_name || '', recent, said: recent[0] ? await lastWords(recent[0].id, 6) : [] };
}

export function BaxiPage({ me, open, all }: { me: string; open: (chat: Chat) => void; all: () => void }) {
  const { data, problem, refresh } = useLive(() => load(me), 5);
  const [pulling, setPulling] = useState(false);
  const { width, height } = useWindowDimensions();
  const now = data?.recent[0], older = data?.recent.slice(1) ?? [];

  return (
    <ScrollView contentContainerStyle={s.page} refreshControl={<RefreshControl refreshing={pulling} tintColor={C.ink} colors={[C.ink]} progressBackgroundColor={C.yellow}
      onRefresh={async () => { setPulling(true); await refresh(); setPulling(false); }} />}>
      <Logo width={Math.min(width * 0.5, 220)} />
      <Robot width={Math.min(width * 0.62, height * 0.32, 320)} asleep={!!problem && !data} />
      <View style={s.sheet}>
        <View style={s.head}>
          <View style={s.hello}>
            <View style={s.marker} />
            <Text style={s.hi} accessibilityRole="header" numberOfLines={1}>{t('Hello')}{data?.name ? `, ${data.name}` : ''}</Text>
          </View>
          {!!now && (
            <Pressable onPress={() => open(now)} accessibilityRole="button" style={({ pressed }) => [wobble, s.small, pressed && { backgroundColor: C.yellow }]}>
              <Text style={s.smallText}>{t('Whole chat')}</Text>
            </Pressable>
          )}
        </View>
        {!!problem && <Text style={s.problem} accessibilityRole="alert">{problem}</Text>}
        {!data && !problem && <ActivityIndicator color={C.ink} size="large" style={{ margin: 30 }} />}
        {!!data && !data.said.length && <View style={[wobble, s.first]}><Text style={s.firstText}>{t('Tell Baxi something you keep putting off.')}</Text></View>}
        {!!data?.said.length && (
          <View style={s.chat} accessibilityLiveRegion="polite">
            {data.said.map((m, i) => <Bubble key={m.id} mine={m.role === 'you'} words={m.body} newest={m.role === 'baxi' && i === data.said.length - 1} />)}
          </View>
        )}
        {!!data && <Text style={s.hint}>{now ? `${day(now.last_at)}, ${clock(now.last_at)}. ` : ''}{t('Talk to Baxi at your desk, and your words appear here.')}</Text>}
      </View>
      {!!older.length && (
        <View style={[wobble, s.card]}>
          <Text style={s.cardTitle} accessibilityRole="header">{t('Earlier chats')}</Text>
          {older.map((chat, i) => (
            <Pressable key={chat.id} onPress={() => open(chat)} accessibilityRole="button" style={({ pressed }) => [s.row, i === 0 && { borderTopWidth: 0 }, pressed && { backgroundColor: C.yellow }]}>
              <Text style={s.time}>{when(chat)}</Text>
              <Text style={s.title} numberOfLines={1}>{chat.title}</Text>
            </Pressable>
          ))}
          <Pressable onPress={all} accessibilityRole="button" style={s.link}><Text style={s.linkText}>{t('See all chats')}</Text></Pressable>
        </View>
      )}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  page: { flexGrow: 1, alignItems: 'center', gap: 14, paddingHorizontal: 12, paddingTop: 14, paddingBottom: 18 },
  sheet: {
    width: '100%', maxWidth: 560, backgroundColor: C.paper, borderColor: C.ink, borderWidth: 4, padding: 14, paddingBottom: 16, gap: 12, boxShadow: `5px 6px 0px ${C.shade}`,
    borderTopLeftRadius: 24, borderTopRightRadius: 32, borderBottomRightRadius: 22, borderBottomLeftRadius: 34,
  },
  head: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
  hello: { flexShrink: 1 },
  marker: { position: 'absolute', left: 0, right: 0, bottom: '10%', height: '30%', backgroundColor: C.desk },
  hi: { color: C.ink, fontSize: 25, lineHeight: 34, fontFamily: F.bold },
  small: { minHeight: 48, justifyContent: 'center', paddingHorizontal: 14, backgroundColor: C.paper },
  smallText: { color: C.ink, fontSize: 16, fontFamily: F.bold },
  chat: { gap: 12, paddingLeft: 14, paddingRight: 2 },
  first: { backgroundColor: C.yellow, borderWidth: 4, padding: 20 },
  firstText: { color: C.ink, fontSize: 20, lineHeight: 29, textAlign: 'center', fontFamily: F.bold },
  hint: { color: C.muted, fontSize: 14, lineHeight: 20, fontFamily: F.body },
  card: { width: '100%', maxWidth: 560, backgroundColor: C.paper, paddingHorizontal: 16, paddingVertical: 12 },
  cardTitle: { color: C.ink, fontSize: 19, lineHeight: 28, fontFamily: F.bold },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 48, borderTopWidth: 2, borderTopColor: C.faint },
  time: { width: 88, color: C.ink, fontSize: 15, fontFamily: F.bold },
  title: { flex: 1, color: C.ink, fontSize: 16, fontFamily: F.body },
  link: { minHeight: 48, justifyContent: 'center', alignSelf: 'flex-start' },
  linkText: { color: C.ink, fontSize: 16, textDecorationLine: 'underline', fontFamily: F.bold },
  problem: { color: C.red, fontSize: 15, lineHeight: 21, fontFamily: F.bold },
});
