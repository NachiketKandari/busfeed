import { Star } from "lucide-react";

export function RatingStars({
  rating,
  size = 15,
  showEmpty = true,
}: {
  rating: number | null;
  size?: number;
  showEmpty?: boolean;
}) {
  if (rating === null) return <span className="rating-empty">No rating</span>;
  const filled = Math.round(rating);
  return (
    <span className="rating-stars" aria-label={`${rating} out of 5`}>
      {Array.from({ length: 5 }).map((_, index) => {
        const active = index < filled;
        if (!active && !showEmpty) return null;
        return (
          <Star
            key={index}
            size={size}
            strokeWidth={1.8}
            className={active ? "star-filled" : "star-empty"}
            fill={active ? "currentColor" : "none"}
          />
        );
      })}
    </span>
  );
}
