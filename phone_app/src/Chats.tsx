import { useState } from 'react';
import { ActivityIndicator, Pressable, RefreshControl, SectionList, StyleSheet, Text, View } from 'react-native';
import { chats, deleteChat, plain, type Chat } from './data';
import { ask, C, F, Robot, wobble } from './ui';
import { useLive } from './useLive';
import { clock, day, daysAgo, groups } from './when';
import { t } from './words';

export function Chats({ me, open }: { me: string; open: (chat: Chat) => void }) {
  const { data, setData, problem, refresh } = useLive(() => chats(me), 15);
  const [pulling, setPulling] = useState(false);
  const [failed, setFailed] = useState('');

  const remove = (chat: Chat) => ask(t('Delete this chat?'), `"${chat.title}"\n${t('It will be gone for good.')}`, t('Delete'), async () => {
    setFailed('');
    try {
      await deleteChat(chat.id);
      setData((now) => now?.filter((c) => c.id !== chat.id) ?? now);
      refresh();
    } catch (e) {
      setFailed(`${t('Not deleted.')} ${plain(e as Error)}`);
    }
  });

  if (!data && !problem) return <View style={s.middle}><ActivityIndicator color={C.ink} size="large" /></View>;
  return (
    <SectionList
      sections={groups(data ?? [])} keyExtractor={(c) => c.id} stickySectionHeadersEnabled={false} contentContainerStyle={s.list}
      refreshControl={<RefreshControl refreshing={pulling} tintColor={C.ink} colors={[C.ink]} progressBackgroundColor={C.yellow}
        onRefresh={async () => { setPulling(true); await refresh(); setPulling(false); }} />}
      ListHeaderComponent={failed || problem ? <Text style={s.problem}>{failed || problem}</Text> : undefined}
      ListEmptyComponent={problem ? undefined : (
        <View style={s.middle}>
          <Robot width={170} />
          <Text style={s.empty}>{t('No chats yet')}</Text>
          <Text style={s.hint}>{t('Sit down with Baxi and say hello.')}{'\n'}{t('Your talk will appear here.')}</Text>
        </View>
      )}
      renderSectionHeader={({ section }) => <Text style={s.group} accessibilityRole="header">{section.title}</Text>}
      renderItem={({ item }) => (
        <Pressable onPress={() => open(item)} onLongPress={() => remove(item)} accessibilityRole="button"
          accessibilityHint={t('Opens the chat. Hold to delete it.')} accessibilityActions={[{ name: 'delete', label: t('Delete') }]}
          onAccessibilityAction={(e) => { if (e.nativeEvent.actionName === 'delete') remove(item); }}
          style={({ pressed }) => [wobble, s.row, pressed && { backgroundColor: C.yellow }]}>
          <Text style={s.title} numberOfLines={1}>{item.title}</Text>
          <Text style={s.time}>{daysAgo(item.last_at) < 2 ? clock(item.last_at) : day(item.last_at)}</Text>
        </Pressable>
      )}
    />
  );
}

const s = StyleSheet.create({
  list: { flexGrow: 1, paddingHorizontal: 14, paddingBottom: 20 },
  middle: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 12, padding: 24 },
  empty: { color: C.ink, fontSize: 22, fontFamily: F.bold, marginTop: 10 },
  hint: { color: C.ink, fontSize: 16, lineHeight: 24, textAlign: 'center', fontFamily: F.body },
  group: { color: C.ink, fontSize: 17, fontFamily: F.bold, paddingHorizontal: 4, paddingTop: 18, paddingBottom: 8 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 56, paddingHorizontal: 14, paddingVertical: 8, marginBottom: 10, backgroundColor: '#fff' },
  title: { flex: 1, color: C.ink, fontSize: 17, fontFamily: F.body },
  time: { color: C.muted, fontSize: 13, fontFamily: F.body },
  problem: { color: C.red, fontSize: 15, padding: 12, fontFamily: F.bold },
});
