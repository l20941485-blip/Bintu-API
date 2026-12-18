export function userInitial(email: string): string {
  const first = email.trim().charAt(0);
  return first ? first.toUpperCase() : '?';
}
