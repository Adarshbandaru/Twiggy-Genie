export type ToastTone = "error" | "warning" | "success" | "info";

export interface ToastItem {
  id: string;
  tone: ToastTone;
  message: string;
}

export function shouldAutoDismissToast(tone: ToastTone): boolean {
  return tone !== "error";
}

export function pushToast(queue: ToastItem[], next: ToastItem, maxVisible = 3): ToastItem[] {
  return [...queue, next].slice(-maxVisible);
}
