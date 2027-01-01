/** What a request leaves out, reason first: the server's reasons are phrases ("already requested"), not nouns to count. */
export function leftOutList(byReason: Record<string, number> | undefined): string[] {
  return Object.entries(byReason ?? {}).map(([reason, n]) => `${reason} (${n})`);
}
