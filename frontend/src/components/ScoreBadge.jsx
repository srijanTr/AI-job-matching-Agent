/** Colored compatibility-score pill (0-100). */
export default function ScoreBadge({ score, size = 'md' }) {
  if (score === null || score === undefined) return null;
  const value = Math.round(score);
  const color =
    value >= 75 ? 'bg-emerald-100 text-emerald-700'
    : value >= 50 ? 'bg-amber-100 text-amber-700'
    : 'bg-red-100 text-red-700';
  const sizing = size === 'lg' ? 'text-lg px-3.5 py-1' : 'text-xs px-2.5 py-0.5';
  return <span className={`badge ${color} ${sizing} font-semibold`}>{value}% match</span>;
}