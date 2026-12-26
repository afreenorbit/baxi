// Baxi's look, drawn like its poster and laptop page: orange desk, ink outlines, cream paper. Its colours, its eyes and the few pieces every screen shares.
import * as Clipboard from 'expo-clipboard';
import { useEffect, useRef, useState } from 'react';
import {
  Alert, Animated, Image, Linking, Platform, Pressable, StyleSheet, Text, TextInput, View, type TextInputProps, type ViewStyle,
} from 'react-native';
import { letterOf, mailto, type Letter } from './letter';
import { t } from './words';

export const C = {
  desk: '#ffa840', shade: '#d6872a', paper: '#fffdf7', ink: '#17120c', yellow: '#f6d776', mine: '#ffdcb0', coral: '#ff6256', green: '#23874a',
  faint: '#d9cfc6', muted: '#6a5d52', red: '#a3211a', eyes: '#ffe14d',
};
/** The lettering has a file for each weight, so use these instead of fontWeight. Indian scripts fall back to the phone's own font. */
export const F = { body: 'Baxi', bold: 'Baxi-Bold' };
export const FONTS = { [F.body]: require('../assets/fonts/Baxi.ttf'), [F.bold]: require('../assets/fonts/Baxi-Bold.ttf') };

/** Uneven corners, as if drawn by hand. */
export const wobble: ViewStyle = { borderColor: C.ink, borderWidth: 3, borderTopLeftRadius: 16, borderTopRightRadius: 24, borderBottomRightRadius: 15, borderBottomLeftRadius: 22 };

/** Baxi's two glowing eyes. They blink now and then, like on the robot. */
export function Eyes({ size = 1, asleep = false }: { size?: number; asleep?: boolean }) {
  const open = useRef(new Animated.Value(1)).current;
  useEffect(() => {
    if (asleep) { open.setValue(0.12); return; }
    open.setValue(1);
    const native = Platform.OS !== 'web';
    const blink = Animated.loop(Animated.sequence([
      Animated.delay(3200),
      Animated.timing(open, { toValue: 0.08, duration: 90, useNativeDriver: native }),
      Animated.timing(open, { toValue: 1, duration: 140, useNativeDriver: native }),
    ]));
    blink.start();
    return () => blink.stop();
  }, [asleep, open]);
  const eye = {
    width: 34 * size, height: 44 * size, borderRadius: 14 * size, backgroundColor: C.eyes,
    boxShadow: `0px 0px ${16 * size}px rgba(255, 225, 77, 0.6)`, transform: [{ scaleY: open }],
  };
  return (
    <View style={{ flexDirection: 'row', gap: 26 * size }} accessible accessibilityLabel="Baxi's eyes">
      <Animated.View style={eye} /><Animated.View style={eye} />
    </View>
  );
}

/** The whole robot, with its eyes alive on its screen. The places are measured on robot.png. */
export function Robot({ width = 220, asleep = false }: { width?: number; asleep?: boolean }) {
  return (
    <View style={{ width, height: width * (1188 / 972) }}>
      <Image source={require('../assets/robot.png')} style={{ width: '100%', height: '100%' }} accessible={false} />
      <View style={[s.face, { transform: [{ rotate: '-2deg' }] }]}><Eyes size={width / 285} asleep={asleep} /></View>
    </View>
  );
}

/** Something said, in the same bubbles as the laptop page: Baxi's have a tail, and its newest words are bigger. */
export function Bubble({ mine, words, time, newest = false }: { mine: boolean; words: string; time?: string; newest?: boolean }) {
  const letter = mine ? null : letterOf(words);
  if (letter) return <Draft letter={letter} time={time} />;
  return (
    <View style={[wobble, s.bubble, mine ? s.you : s.baxi, newest && s.newest]} accessible accessibilityLabel={`${mine ? t('You') : 'Baxi'}: ${words}`}>
      {!mine && <Image source={require('../assets/tail.png')} style={s.tail} accessible={false} />}
      <Text selectable style={[s.words, newest && s.newestWords]}>{words}</Text>
      {!!time && <Text style={s.time}>{time}</Text>}
    </View>
  );
}

/** An email Baxi wrote. The app never sends it: it can be copied, or opened in the phone's own email app. */
function Draft({ letter: l, time }: { letter: Letter; time?: string }) {
  const [said, setSaid] = useState('');
  const open = (url: string) => Linking.openURL(url).catch(() => setSaid(t("I couldn't open that on this phone.")));
  return (
    <View style={[wobble, s.bubble, s.baxi, s.draft]}>
      <Text selectable style={s.label}>{t('Recipient')}: {l.to}</Text>
      <Text selectable style={s.label}>{t('Subject')}: {l.subject}</Text>
      <Text selectable style={s.words}>{l.body}</Text>
      {!!l.blanks.length && <Text style={s.label}>{t('Still blank')}: {l.blanks.join(', ')}</Text>}
      {!!l.address && <Text selectable style={s.small}>{t('Address Baxi found')}: {l.address}. {t('Check it before you use it.')}</Text>}
      {l.sources.map((x) => <Text key={x.url} style={[s.small, s.link]} accessibilityRole="link" onPress={() => open(x.url)}>{x.title}</Text>)}
      <Button label={t('Copy')} kind="plain" onPress={() => { Clipboard.setStringAsync(l.body).then(() => setSaid(t('Copied')), () => setSaid(t('Something went wrong. Try again in a moment.'))); }} />
      <Button label={t('Open in my email app')} onPress={() => open(mailto(l))} />
      {!!said && <Text style={s.small} accessibilityLiveRegion="polite">{said}</Text>}
      {!!time && <Text style={s.time}>{time}</Text>}
    </View>
  );
}

/** Just its screen, for the corner of a page. */
export function Face() {
  return <View style={s.chip}><Eyes size={0.34} /></View>;
}

export function Logo({ width = 200 }: { width?: number }) {
  return <Image source={require('../assets/logo.png')} style={{ width, height: width * (285 / 762) }} accessible accessibilityRole="header" accessibilityLabel="Baxi" />;
}

export function Button({ label, onPress, kind = 'main', disabled = false }: {
  label: string; onPress: () => void; kind?: 'main' | 'plain' | 'danger'; disabled?: boolean;
}) {
  return (
    <Pressable accessibilityRole="button" accessibilityState={{ disabled }} disabled={disabled} onPress={onPress}
      style={({ pressed }) => [wobble, s.button, kind === 'main' ? s.main : s.plain, pressed && s.pressed, disabled && { opacity: 0.55 }]}>
      <Text style={[s.buttonText, kind === 'danger' && { color: C.red }]}>{label}</Text>
    </Pressable>
  );
}

export function Field({ label, hint, style, ...input }: TextInputProps & { label: string; hint?: string }) {
  const [on, setOn] = useState(false);
  return (
    <View style={{ gap: 6 }}>
      <Text style={s.label}>{label}</Text>
      <TextInput accessibilityLabel={label} placeholder={hint} placeholderTextColor={C.muted} selectionColor={C.desk} {...input}
        onFocus={() => setOn(true)} onBlur={() => setOn(false)}
        style={[wobble, s.input, input.multiline && { minHeight: 92, textAlignVertical: 'top' }, on && { backgroundColor: '#fff3cf' }, style]} />
    </View>
  );
}

/** "Are you sure?" before anything is deleted. */
export function ask(title: string, words: string, yes: string, then: () => void) {
  if (Platform.OS === 'web') {
    if (globalThis.confirm(`${title}\n${words}`)) then();
    return;
  }
  Alert.alert(title, words, [{ text: t('Cancel'), style: 'cancel' }, { text: yes, style: 'destructive', onPress: then }]);
}

const s = StyleSheet.create({
  face: { position: 'absolute', left: '23.7%', top: '16.2%', width: '59.6%', height: '36.6%', alignItems: 'center', justifyContent: 'center' },
  chip: { backgroundColor: '#000', borderColor: C.ink, borderWidth: 3, borderRadius: 9, paddingHorizontal: 13, paddingVertical: 9, transform: [{ rotate: '-2deg' }] },
  bubble: { maxWidth: '86%', paddingHorizontal: 14, paddingVertical: 8 },
  you: { alignSelf: 'flex-end', backgroundColor: C.mine, borderTopLeftRadius: 24, borderTopRightRadius: 15, borderBottomRightRadius: 22, borderBottomLeftRadius: 16 },
  baxi: { alignSelf: 'flex-start', backgroundColor: C.yellow },
  newest: { paddingHorizontal: 17, paddingVertical: 12 },
  tail: { position: 'absolute', left: -18, bottom: 10, width: 19, height: 20 },
  words: { color: C.ink, fontSize: 16, lineHeight: 24, fontFamily: F.body },
  newestWords: { fontSize: 19, lineHeight: 27, fontFamily: F.bold },
  time: { color: '#5b4e42', fontSize: 12, alignSelf: 'flex-end', marginTop: 2, fontFamily: F.body },
  button: { minHeight: 52, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 18 },
  main: { backgroundColor: C.desk },
  plain: { backgroundColor: C.paper },
  pressed: { backgroundColor: C.yellow, transform: [{ translateY: 2 }] },
  buttonText: { color: C.ink, fontSize: 17, fontFamily: F.bold },
  draft: { gap: 10, width: '94%', maxWidth: '94%', paddingVertical: 14 },
  small: { color: C.ink, fontSize: 14, lineHeight: 20, fontFamily: F.body },
  link: { textDecorationLine: 'underline', paddingVertical: 4 },
  label: { color: C.ink, fontSize: 15, fontFamily: F.bold },
  input: { color: C.ink, backgroundColor: '#fff', paddingHorizontal: 14, paddingVertical: 12, fontSize: 16, fontFamily: F.body },
});
