import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState } from 'react-native';
import { plain } from './data';

/** Loads something, and again every few seconds while the app is open, so new words from the desk appear by themselves. */
export function useLive<T>(load: () => Promise<T>, seconds: number) {
  const [data, setData] = useState<T | null>(null);
  const [problem, setProblem] = useState('');
  const turn = useRef(0);
  const latest = useRef(load);
  latest.current = load;

  const refresh = useCallback(async () => {
    const mine = ++turn.current;
    try {
      const found = await latest.current();
      if (mine === turn.current) { setData(found); setProblem(''); }     // an older, slower answer must not replace a newer one
    } catch (e) {
      if (mine === turn.current) setProblem(plain(e as Error));
    }
  }, []);

  useEffect(() => {
    let stopped = false, timer: ReturnType<typeof setTimeout>;
    const round = async () => {
      if (AppState.currentState !== 'background') await refresh();
      if (!stopped) timer = setTimeout(round, seconds * 1000);
    };
    round();
    const back = AppState.addEventListener('change', (state) => { if (state === 'active') refresh(); });
    return () => { stopped = true; turn.current++; clearTimeout(timer); back.remove(); };
  }, [refresh, seconds]);

  return { data, setData, problem, refresh };
}
