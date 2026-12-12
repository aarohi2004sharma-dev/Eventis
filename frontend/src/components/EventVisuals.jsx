const CATEGORY_ACCENTS = [
  {
    match: /music|concert|jazz|fest|band|show/i,
    bg: "bg-butter/70",
    badge: "bg-surface/90 text-ink border border-yellow/50",
    iconColor: "text-coral",
  },
  {
    match: /tech|conf|workshop|summit|expo|code|design/i,
    bg: "bg-mint/35",
    badge: "bg-surface/90 text-ink border border-mint",
    iconColor: "text-ink",
  },
  {
    match: /art|theater|theatre|comedy|film|expo/i,
    bg: "bg-yellow/45",
    badge: "bg-surface/90 text-ink border border-yellow",
    iconColor: "text-coral",
  },
];

const DEFAULT_ACCENT = {
  bg: "bg-butter/55",
  badge: "bg-surface/90 text-ink border border-border",
  iconColor: "text-coral",
};

function getCategoryAccent(category) {
  const value = String(category ?? "");
  return CATEGORY_ACCENTS.find((entry) => entry.match.test(value)) ?? DEFAULT_ACCENT;
}

export function EventArtworkBanner({ category, eventCode, compact = false }) {
  const accent = getCategoryAccent(category);

  return (
    <div
      className={`relative overflow-hidden border-b border-border ${accent.bg} ${
        compact ? "px-5 py-3.5" : "px-6 py-4"
      }`}
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-4 -top-6 h-20 w-20 rounded-full bg-surface/40"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute right-10 -bottom-7 h-14 w-14 rounded-full bg-yellow/30"
      />

      <div className="relative flex flex-wrap items-center justify-between gap-2">
        <span
          className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold shadow-2xs ${accent.badge}`}
        >
          <svg
            viewBox="0 0 20 20"
            fill="currentColor"
            className={`h-3.5 w-3.5 ${accent.iconColor}`}
            aria-hidden="true"
          >
            <path d="M2 6a2 2 0 012-2h12a2 2 0 012 2v2a2 2 0 100 4v2a2 2 0 01-2 2H4a2 2 0 01-2-2v-2a2 2 0 100-4V6z" />
          </svg>
          {category}
        </span>
        <span className="rounded-md bg-surface/85 px-2.5 py-0.5 font-mono text-xs font-semibold text-ink/80">
          {eventCode}
        </span>
      </div>
    </div>
  );
}

export function SeatAvailabilityBar({ availableSeats, totalSeats }) {
  const safeTotal = Number.isFinite(Number(totalSeats)) && Number(totalSeats) > 0 ? Number(totalSeats) : 0;
  const safeAvailable = Math.max(0, Math.min(safeTotal || Number(availableSeats) || 0, Number(availableSeats) || 0));
  const percent = safeTotal > 0 ? Math.round((safeAvailable / safeTotal) * 100) : 0;
  const soldOut = safeAvailable <= 0;

  return (
    <div className="w-full" aria-hidden="true">
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-border/80">
        <div
          className={`h-full rounded-full transition-all duration-300 ${
            soldOut ? "bg-disabled" : percent <= 20 ? "bg-yellow" : "bg-mint"
          }`}
          style={{ width: `${soldOut ? 0 : Math.max(6, percent)}%` }}
        />
      </div>
    </div>
  );
}
