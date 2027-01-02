// The mark used for the home-screen icon and link previews.
export function Mark({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64">
      <rect width="64" height="64" rx="14" fill="#1b1f2a" />
      <path d="M10 52c0-22 9-36 22-36s22 14 22 36z" fill="#e8925a" />
      <path d="M22 52c0-11 4-19 10-19s10 8 10 19z" fill="#1b1f2a" />
    </svg>
  )
}
