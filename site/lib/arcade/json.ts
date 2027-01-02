// JSON that Python also writes: Discord IDs are bare numbers too big for JavaScript, so carry their digits as marked strings.
const MARK = "\u0001big:"
export function parse(raw: string): any {
  const safe = raw.replace(/("(?:\\.|[^"\\])*")|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g, (token, str) =>
    str || !/^-?\d+$/.test(token) || Number.isSafeInteger(Number(token)) ? token : JSON.stringify(MARK + token))
  return JSON.parse(safe)
}
export const stringify = (value: unknown) => JSON.stringify(value).replace(/"\\u0001big:(-?\d+)"/g, "$1")
export const big = (digits: string) => (Number.isSafeInteger(Number(digits)) ? Number(digits) : MARK + digits)
export const digits = (value: unknown) => String(value).replace(MARK, "")
