import { useEffect, useState } from 'react';

export type AnimationLevel = 'off' | 'low' | 'full' | 'auto';

const STORAGE_KEY = 'phenom_animation_level';

export function useAnimationLevel() {
  const [animationLevel, setAnimationLevel] = useState<AnimationLevel>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY) as AnimationLevel | null;
      if (saved && ['off', 'low', 'full', 'auto'].includes(saved)) return saved;
    } catch {
      // ignore storage failure
    }
    return 'auto';
  });

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, animationLevel);
    } catch {
      // ignore
    }
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const effective = prefersReduced ? 'off' : animationLevel;
    document.documentElement.setAttribute('data-animation-level', effective);
  }, [animationLevel]);

  return { animationLevel, setAnimationLevel };
}
