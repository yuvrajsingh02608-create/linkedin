export default function Skeleton({ rows = 4, height = 20, className = "" }) {
  return (
    <div className={`ui-skeleton-stack ${className}`.trim()} aria-busy="true" aria-label="Loading content">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="ui-skeleton-line"
          style={{
            height: `${height}px`,
            width: i === rows - 1 ? "72%" : "100%",
          }}
        />
      ))}
    </div>
  );
}
