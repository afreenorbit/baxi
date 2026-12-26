import { useState } from 'react';
import { FlatList, Modal, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Button, C, F, wobble } from './ui';
import { LANGUAGES, t, useLanguage } from './words';

export function LanguagePicker({ choose }: { choose: (code: string) => void }) {
  const now = useLanguage();
  const [open, setOpen] = useState(false);
  const [, own, english] = LANGUAGES.find(([code]) => code === now)!;
  return (
    <>
      <Pressable onPress={() => setOpen(true)} accessibilityRole="button" accessibilityLabel={`${t('Language')}: ${english || own}`} style={[wobble, s.chosen]}>
        <Text style={s.own}>{own}</Text>
        <Text style={s.english}>{t('Change')}</Text>
      </Pressable>
      <Modal visible={open} animationType="slide" onRequestClose={() => setOpen(false)}>
        <SafeAreaView style={s.page}>
          <Text style={s.title} accessibilityRole="header">{t('Language')}</Text>
          <FlatList data={LANGUAGES} keyExtractor={([code]) => code} contentContainerStyle={{ gap: 8, padding: 14 }} initialNumToRender={LANGUAGES.length}
            renderItem={({ item: [code, name, inEnglish] }) => (
              <Pressable onPress={() => { setOpen(false); choose(code); }} accessibilityRole="radio" accessibilityState={{ checked: code === now }}
                accessibilityLabel={inEnglish || name} style={[wobble, s.row, code === now && { backgroundColor: C.yellow }]}>
                <Text style={s.own}>{name}</Text>
                <Text style={s.english}>{inEnglish}</Text>
              </Pressable>
            )} />
          <View style={{ padding: 14 }}><Button kind="plain" label={t('Close')} onPress={() => setOpen(false)} /></View>
        </SafeAreaView>
      </Modal>
    </>
  );
}

const s = StyleSheet.create({
  page: { flex: 1, backgroundColor: C.desk },
  title: { color: C.ink, fontSize: 28, fontFamily: F.bold, paddingHorizontal: 18, paddingTop: 14 },
  chosen: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12, minHeight: 50, paddingHorizontal: 14, backgroundColor: '#fff' },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12, minHeight: 54, paddingHorizontal: 16, backgroundColor: C.paper },
  own: { color: C.ink, fontSize: 18, lineHeight: 30, fontFamily: F.body },
  english: { color: C.muted, fontSize: 14, fontFamily: F.body },
});
