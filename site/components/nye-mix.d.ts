export function createMix(): {
  S: { look: number }
  init(ctx: BaseAudioContext, dest: AudioNode, clock?: () => number): unknown
  party(): void
  cheer(): void
  tick(): void
  stop(): void
}
