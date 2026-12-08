import React, { createContext, useContext, useEffect, useMemo, useState } from "react";

export type ThemeMode = "light" | "dark";

export interface InterfacePreferences {
  compactTables: boolean;
  defaultOverlayOpacity: number;
  showCadEdgesByDefault: boolean;
}

interface ThemeContextValue {
  theme: ThemeMode;
  setTheme: (theme: ThemeMode) => void;
  toggleTheme: () => void;
  preferences: InterfacePreferences;
  updatePreferences: (patch: Partial<InterfacePreferences>) => void;
}

const THEME_STORAGE_KEY = "cadvision-theme";
const PREFS_STORAGE_KEY = "cadvision-prefs";

const DEFAULT_PREFS: InterfacePreferences = {
  compactTables: false,
  defaultOverlayOpacity: 0.38,
  showCadEdgesByDefault: true,
};

const ThemeContext = createContext<ThemeContextValue | null>(null);

function readInitialTheme(): ThemeMode {
  try {
    const qp = new URLSearchParams(window.location.search).get("theme");
    if (qp === "light" || qp === "dark") {
      return qp;
    }
    const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === "light" || saved === "dark") {
      return saved;
    }
  } catch {
    // Ignore storage unavailability
  }
  return "dark";
}

function readInitialPrefs(): InterfacePreferences {
  try {
    const raw = window.localStorage.getItem(PREFS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<InterfacePreferences>;
      return { ...DEFAULT_PREFS, ...parsed };
    }
  } catch {
    // Ignore malformed preferences
  }
  return DEFAULT_PREFS;
}

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [theme, setThemeState] = useState<ThemeMode>(readInitialTheme);
  const [preferences, setPreferences] = useState<InterfacePreferences>(readInitialPrefs);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    document.documentElement.style.colorScheme = theme;
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // Ignore storage write error
    }
  }, [theme]);

  const clearThemeQueryParam = () => {
    try {
      const url = new URL(window.location.href);
      if (url.searchParams.has("theme")) {
        url.searchParams.delete("theme");
        window.history.replaceState({}, "", url.toString());
      }
    } catch {
      // Ignore history errors
    }
  };

  const setTheme = (next: ThemeMode) => {
    clearThemeQueryParam();
    setThemeState(next);
  };
  const toggleTheme = () => {
    clearThemeQueryParam();
    setThemeState((prev) => (prev === "dark" ? "light" : "dark"));
  };

  const updatePreferences = (patch: Partial<InterfacePreferences>) => {
    setPreferences((prev) => {
      const next = { ...prev, ...patch };
      try {
        window.localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage write error
      }
      return next;
    });
  };

  const value = useMemo(
    () => ({ theme, setTheme, toggleTheme, preferences, updatePreferences }),
    [theme, preferences],
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
};

export function useTheme(): ThemeContextValue {
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    throw new Error("useTheme must be used inside ThemeProvider");
  }
  return ctx;
}
