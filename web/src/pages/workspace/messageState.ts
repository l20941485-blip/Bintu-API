export type AnswerState = 'answered' | 'abstained' | 'error';

export const ABSTAIN_FALLBACK = 'Insufficient evidence in this source to answer reliably.';

export function answerState(msg: { abstained?: boolean; isError?: boolean }): AnswerState {
  if (msg.isError) return 'error';
  if (msg.abstained) return 'abstained';
  return 'answered';
}

export function badgeLabel(state: AnswerState, confidence?: string): string {
  if (state === 'abstained') return 'Not enough evidence';
  if (state === 'error') return confidence || 'Request failed';
  return confidence || 'Grounded';
}

export const TONES: Record<AnswerState, { border: string; avatar: string; badge: string }> = {
  answered: {
    border: 'border-[#E2E8F0] dark:border-[#272C36]',
    avatar: 'bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240]',
    badge: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300',
  },
  abstained: {
    border: 'border-amber-300 dark:border-amber-700',
    avatar: 'bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800',
    badge: 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300',
  },
  error: {
    border: 'border-rose-300 dark:border-rose-700',
    avatar: 'bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-800',
    badge: 'bg-rose-100 text-rose-900 dark:bg-rose-950 dark:text-rose-300',
  },
};
