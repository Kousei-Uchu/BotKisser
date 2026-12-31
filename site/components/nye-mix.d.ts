export function createMix(): {
  S: { look: number }
  init(ctx: BaseAudioContext, dest: AudioNode, clock?: () => number): unknown
  party(): void
  section(i: number): void
  cheer(): void
  stop(): void
}
