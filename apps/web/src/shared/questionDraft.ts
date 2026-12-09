// A question being written in Question Lab, held in memory only so it survives moving between
// Many Ways of Knowing and Question Lab in one visit. Never persisted until the person saves it (no autosave:).
import { useSyncExternalStore } from "react";

export interface QuestionDraft { text: string; property: string | null; place: string; time: string; scale: string; missing: string[] }
const empty: QuestionDraft = { text: "", property: null, place: "", time: "", scale: "", missing: [] };
let current = empty;
const listeners = new Set<() => void>();
export const setQuestionDraft = (patch: Partial<QuestionDraft>) => { current = { ...current, ...patch }; listeners.forEach((l) => l()); };
export const clearQuestionDraft = () => { current = empty; listeners.forEach((l) => l()); };
export const useQuestionDraft = () => useSyncExternalStore((cb) => { listeners.add(cb); return () => { listeners.delete(cb); }; }, () => current);
