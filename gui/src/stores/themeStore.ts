import { create } from 'zustand';

export type ThemeMode = 'dark' | 'light' | 'colorblind';

interface ThemeState {
  theme: ThemeMode;
  toggleTheme: () => void;
  setTheme: (theme: ThemeMode) => void;
}

function applyThemeAttr(theme: ThemeMode) {
  if (typeof document === 'undefined') return;
  if (theme === 'dark') {
    document.documentElement.removeAttribute('data-theme');
  } else {
    document.documentElement.setAttribute('data-theme', theme);
  }
}

export const useThemeStore = create<ThemeState>((set) => ({
  theme: 'dark',
  toggleTheme: () =>
    set((state) => {
      const order: ThemeMode[] = ['dark', 'light', 'colorblind'];
      const next = order[(order.indexOf(state.theme) + 1) % order.length];
      applyThemeAttr(next);
      return { theme: next };
    }),
  setTheme: (theme) => {
    applyThemeAttr(theme);
    set({ theme });
  },
}));
