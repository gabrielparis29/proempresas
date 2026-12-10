// Red (0%) to green (100%) through yellow, darker-to-lighter so the fill itself reads as a
// gradient instead of a flat color -- shared by InstanceCard's progress bar and the Levantamiento
// header's % badge so the same percentage always reads as the same color in both places.
export function progressGradient(percent) {
  const hue = Math.max(0, Math.min(100, percent)) * 1.2
  return `linear-gradient(90deg, hsl(${hue}, 70%, 38%), hsl(${hue}, 85%, 55%))`
}

// Black or white text, whichever reads against progressGradient's darker stop -- the standard YIQ
// perceived-brightness formula (ITU-R BT.601), the usual pick for deciding readable text color
// against an arbitrary background.
export function progressTextColor(percent) {
  const hue = Math.max(0, Math.min(100, percent)) * 1.2
  const [r, g, b] = hslToRgb(hue, 70, 38)
  const yiq = (r * 299 + g * 587 + b * 114) / 1000
  return yiq >= 128 ? 'var(--content-full)' : 'var(--content-inverse)'
}

function hslToRgb(h, s, l) {
  s /= 100
  l /= 100
  const k = (n) => (n + h / 30) % 12
  const a = s * Math.min(l, 1 - l)
  const f = (n) => l - a * Math.max(-1, Math.min(k(n) - 3, 9 - k(n), 1))
  return [f(0), f(8), f(4)].map((v) => Math.round(v * 255))
}
