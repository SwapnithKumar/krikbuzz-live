import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { TRANSLATIONS, type LanguageCode, type TranslationStrings } from "../../i18n/translations";

export type ThemeMode = "dark" | "light";

interface PreferencesContextValue {
  theme: ThemeMode;
  preference: ThemeMode | "system";
  setPreference: (mode: ThemeMode | "system") => void;
  language: LanguageCode;
  t: TranslationStrings;
}

const THEME_KEY = "krikbuzz:theme";
const language: LanguageCode = "en";

const PreferencesContext = createContext<PreferencesContextValue | null>(null);

function readSystemTheme(): ThemeMode {
  return window.matchMedia?.("(prefers-color-scheme: light)").matches ? "light" : "dark";
}

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [preference, setPreference] = useState<ThemeMode | "system">(() => {
    const saved = localStorage.getItem(THEME_KEY);
    return saved === "dark" || saved === "light" ? saved : "system";
  });
  const [system, setSystem] = useState(readSystemTheme);
  const theme = preference === "system" ? system : preference;
  useEffect(() => {
    const media = window.matchMedia?.("(prefers-color-scheme: light)");
    const update = () => setSystem(readSystemTheme());
    media?.addEventListener?.("change", update);
    return () => media?.removeEventListener?.("change", update);
  }, []);
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, preference);
  }, [theme, preference]);

  return (
    <PreferencesContext.Provider
      value={{ theme, preference, setPreference, language, t: TRANSLATIONS[language] }}
    >
      {children}
    </PreferencesContext.Provider>
  );
}

export function usePreferences(): PreferencesContextValue {
  const ctx = useContext(PreferencesContext);
  if (!ctx) {
    // Graceful default for isolated component unit tests
    return {
      theme: "dark",
      preference: "system",
      setPreference: () => {},
      language: "en",
      t: TRANSLATIONS.en,
    };
  }
  return ctx;
}
