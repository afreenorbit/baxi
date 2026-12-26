import { useState } from 'react';
import { ActivityIndicator, Pressable, RefreshControl, SectionList, StyleSheet, Text, View } from 'react-native';
import { chats, deleteChat, plain, type Chat } from './data';
import { ask, C, Eyes } from './ui';
import { useLive } from './useLive';
import { clock, day, daysAgo, groups } from './when';

export function Chats({ me, open }: { me: string; open: (chat: Chat) => void }) {
  const { data, setData, problem, refresh } = useLive(() => chats(me), 15);
  const [pulling, setPulling] = useState(false);
  const [failed, setFailed] = useState('');

  const remove = (chat: Chat) => ask('Delete this chat?', `"${chat.title}" will be gone for good.`, 'Delete', async () => {
    setFailed('');
    try {
      await deleteChat(chat.id);
      setData((now) => now?.filter((c) => c.id !== chat.id) ?? now);
      refresh();
    } catch (e) {
      setFailed(`Not deleted. ${plain(e as Error)}`);
    }
  });

  if (!data && !problem) return <View style={s.middle}><ActivityIndicator color={C.yellow} size="large" /></View>;
  return (
    <SectionList
      sections={groups(data ?? [])} keyExtractor={(c) => c.id} stickySectionHeadersEnabled={false} contentContainerStyle={s.list}
      refreshControl={<RefreshControl refreshing={pulling} tintColor={C.yellow} colors={[C.ink]} progressBackgroundColor={C.yellow}
        onRefresh={async () => { setPulling(true); await refresh(); setPulling(false); }} />}
      ListHeaderComponent={failed || problem ? <Text style={s.problem}>{failed || problem}</Text> : undefined}
      ListEmptyComponent={problem ? undefined : (
        <View style={s.middle}>
          <Eyes />
          <Text style={s.empty}>No chats yet</Text>
          <Text style={s.hint}>Sit down with Baxi and say hello.{'\n'}Your talk will appear here.</Text>
        </View>
      )}
      renderSectionHeader={({ section }) => <Text style={s.group} accessibilityRole="header">{section.title}</Text>}
      renderItem={({ item }) => (
        <Pressable onPress={() => open(item)} onLongPress={() => remove(item)} accessibilityRole="button"
          accessibilityHint="Opens the chat. Hold to delete it." accessibilityActions={[{ name: 'delete', label: 'Delete' }]}
          onAccessibilityAction={(e) => { if (e.nativeEvent.actionName === 'delete') remove(item); }}
          style={({ pressed }) => [s.row, pressed && { backgroundColor: C.raise }]}>
          <Text style={s.title} numberOfLines={1}>{item.title}</Text>
          <Text style={s.time}>{daysAgo(item.last_at) < 2 ? clock(item.last_at) : day(item.last_at)}</Text>
        </Pressable>
      )}
    />
  );
}

const s = StyleSheet.create({
  list: { flexGrow: 1, paddingHorizontal: 12, paddingBottom: 24 },
  middle: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 14, padding: 24 },
  empty: { color: C.text, fontSize: 20, fontWeight: '700', marginTop: 14 },
  hint: { color: C.muted, fontSize: 16, lineHeight: 23, textAlign: 'center' },
  group: { color: C.muted, fontSize: 14, fontWeight: '700', paddingHorizontal: 12, paddingTop: 22, paddingBottom: 6 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 52, paddingHorizontal: 12, borderRadius: 12 },
  title: { flex: 1, color: C.text, fontSize: 17 },
  time: { color: C.muted, fontSize: 13 },
  problem: { color: C.red, fontSize: 15, padding: 12 },
});
