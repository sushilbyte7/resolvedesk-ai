// Minimal class-name joiner (Motion Primitives components expect a `cn` util).
export function cn(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(' ')
}
