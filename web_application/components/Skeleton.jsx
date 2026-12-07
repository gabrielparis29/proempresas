// A single shimmering grey placeholder block -- the "content is loading" cue used everywhere
// real data would otherwise pop in with nothing to announce it first. Composed into shapes
// (a row, a card, a couple of lines) by whichever screen needs them, via className/style.
export default function Skeleton({ className = '', style }) {
  return <div className={`skeleton ${className}`} style={style} aria-hidden="true" />
}
