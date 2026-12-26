export interface ToastMessage {
  id: string;
  text: string;
  tone: 'info' | 'success' | 'warn' | 'error';
}
