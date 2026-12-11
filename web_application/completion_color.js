// Red (0%) to green (100%) through yellow, darker-to-lighter so the fill itself reads as a
// gradient instead of a flat color -- shared by InstanceCard's progress bar and the Levantamiento
// header's % badge so the same percentage always reads as the same color in both places.
export function progressGradient(percent) {
  const hue = Math.max(0, Math.min(100, percent)) * 1.2
  return `linear-gradient(90deg, hsl(${hue}, 70%, 38%), hsl(${hue}, 85%, 55%))`
}

// Same red-to-green hue scale as progressGradient's darker stop, as a solid color -- for where the
// percentage itself should read as colored text (the Levantamiento header's % number) instead of
// filling a background.
export function progressColor(percent) {
  const hue = Math.max(0, Math.min(100, percent)) * 1.2
  return `hsl(${hue}, 70%, 38%)`
}
