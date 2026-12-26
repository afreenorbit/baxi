import { useMemo } from 'react';
import { ActivityIndicator, FlatList, StyleSheet, Text, View } from 'react-native';
import { messages, type Chat } from './data';
import { Bubble, C, F } from './ui';
import { useLive } from './useLive';
import { clock, day } from './when';
import { t } from './words';

export function OneChat({ chat }: { chat: Chat }) {
  const { data, problem } = useLive(() => messages(chat.id), 5);
  // The list is drawn upside down, so it opens at the newest words and stays there while you talk.
  const newest = useMemo(() => [...(data ?? [])].reverse(), [data]);
  if (!data) {
    return (
      <View style={s.middle}>
        {problem ? <Text style={s.problem}>{problem}</Text> : <ActivityIndicator color={C.ink} size="large" />}
      </View>
    );
  }
  if (!data.length) return <View style={s.middle}><Text style={s.when}>{t('This chat was deleted.')}</Text></View>;
  return (
    <>
      {!!problem && <Text style={s.problem}>{problem}</Text>}
      <FlatList data={newest} inverted keyExtractor={(m) => m.id} contentContainerStyle={s.list} initialNumToRender={20}
        ListFooterComponent={<Text style={s.when}>{day(chat.started_at)}, {clock(chat.started_at)}</Text>}
        renderItem={({ item }) => <Bubble mine={item.role === 'you'} words={item.body} time={clock(item.said_at)} />} />
    </>
  );
}

const s = StyleSheet.create({
  list: { padding: 14, paddingLeft: 24, gap: 12 },
  middle: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  when: { color: C.muted, fontSize: 14, textAlign: 'center', paddingBottom: 6, fontFamily: F.body },
  problem: { color: C.red, fontSize: 15, padding: 12, textAlign: 'center', fontFamily: F.bold },
});
