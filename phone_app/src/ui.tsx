// Baxi's look: its colours, its eyes and the few pieces every screen shares.
import { useEffect, useRef, useState } from 'react';
import { Alert, Animated, Platform, Pressable, StyleSheet, Text, TextInput, View, type TextInputProps } from 'react-native';

export const C = {
  bg: '#100f0d', card: '#1d1b18', raise: '#2b2723', line: '#3a3530', text: '#f4f0ea', muted: '#a89f94', yellow: '#ffe646', ink: '#1c1800', red: '#ff7a70',
};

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
    width: 34 * size, height: 44 * size, borderRadius: 14 * size, backgroundColor: C.yellow,
    boxShadow: `0px 0px ${22 * size}px rgba(255, 230, 70, 0.5)`, transform: [{ scaleY: open }],
  };
  return (
    <View style={{ flexDirection: 'row', gap: 26 * size }} accessible accessibilityLabel="Baxi's eyes">
      <Animated.View style={eye} /><Animated.View style={eye} />
    </View>
  );
}

export function Button({ label, onPress, kind = 'main', disabled = false }: {
  label: string; onPress: () => void; kind?: 'main' | 'plain' | 'danger'; disabled?: boolean;
}) {
  return (
    <Pressable accessibilityRole="button" accessibilityState={{ disabled }} disabled={disabled} onPress={onPress}
      style={({ pressed }) => [s.button, kind === 'main' ? s.main : s.plain, (pressed || disabled) && { opacity: 0.6 }]}>
      <Text style={[s.buttonText, { color: kind === 'main' ? C.ink : kind === 'danger' ? C.red : C.text }]}>{label}</Text>
    </Pressable>
  );
}

export function Field({ label, hint, style, ...input }: TextInputProps & { label: string; hint?: string }) {
  const [on, setOn] = useState(false);
  return (
    <View style={{ gap: 6 }}>
      <Text style={s.label}>{label}</Text>
      <TextInput accessibilityLabel={label} placeholder={hint} placeholderTextColor="#7d756c" selectionColor={C.yellow} {...input}
        onFocus={() => setOn(true)} onBlur={() => setOn(false)}
        style={[s.input, input.multiline && { minHeight: 92, textAlignVertical: 'top' }, on && { borderColor: C.yellow }, style]} />
    </View>
  );
}

/** "Are you sure?" before anything is deleted. */
export function ask(title: string, words: string, yes: string, then: () => void) {
  if (Platform.OS === 'web') {
    if (globalThis.confirm(`${title}\n${words}`)) then();
    return;
  }
  Alert.alert(title, words, [{ text: 'Cancel', style: 'cancel' }, { text: yes, style: 'destructive', onPress: then }]);
}

const s = StyleSheet.create({
  button: { minHeight: 50, borderRadius: 14, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 18 },
  main: { backgroundColor: C.yellow },
  plain: { backgroundColor: C.raise },
  buttonText: { fontSize: 16, fontWeight: '700' },
  label: { color: C.muted, fontSize: 14, fontWeight: '600' },
  input: {
    color: C.text, backgroundColor: C.card, borderColor: C.line, borderWidth: 1, borderRadius: 14, paddingHorizontal: 14, paddingVertical: 13, fontSize: 16,
  },
});
