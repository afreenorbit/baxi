import { useMemo } from 'react';
import { ActivityIndicator, FlatList, StyleSheet, Text, View } from 'react-native';
import { messages, type Chat, type Message } from './data';
import { C, F, wobble } from './ui';
import { useLive } from './useLive';
import { clock, day } from './when';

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
  if (!data.length) return <View style={s.middle}><Text style={s.when}>This chat was deleted.</Text></View>;
  return (
    <>
      {!!problem && <Text style={s.problem}>{problem}</Text>}
      <FlatList data={newest} inverted keyExtractor={(m) => m.id} contentContainerStyle={s.list} initialNumToRender={20}
        ListFooterComponent={<Text style={s.when}>{day(chat.started_at)}, {clock(chat.started_at)}</Text>}
        renderItem={({ item }) => <Bubble m={item} />} />
    </>
  );
}

function Bubble({ m }: { m: Message }) {
  const mine = m.role === 'you';
  return (
    <View style={[wobble, s.bubble, mine ? s.mine : s.baxi]} accessible accessibilityLabel={`${mine ? 'You' : 'Baxi'} said: ${m.body}`}>
      <Text selectable style={s.words}>{m.body}</Text>
      <Text style={s.time}>{clock(m.said_at)}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  list: { padding: 14, gap: 12 },
  middle: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  bubble: { maxWidth: '86%', paddingHorizontal: 14, paddingTop: 9, paddingBottom: 7 },
  mine: { alignSelf: 'flex-end', backgroundColor: C.mine, borderBottomRightRadius: 3 },
  baxi: { alignSelf: 'flex-start', backgroundColor: C.yellow, borderBottomLeftRadius: 3 },
  words: { color: C.ink, fontSize: 16, lineHeight: 24, fontFamily: F.body },
  time: { color: '#5b4e42', fontSize: 12, alignSelf: 'flex-end', marginTop: 2, fontFamily: F.body },
  when: { color: C.muted, fontSize: 14, textAlign: 'center', paddingBottom: 6, fontFamily: F.body },
  problem: { color: C.red, fontSize: 15, padding: 12, textAlign: 'center', fontFamily: F.bold },
});
