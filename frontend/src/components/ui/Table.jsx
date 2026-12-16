export default function Table({ children, stickyHeader = false, className = "" }) {
  return (
    <div className={`table-wrap ${stickyHeader ? "table-sticky" : ""} ${className}`.trim()}>
      <table className="data-table">{children}</table>
    </div>
  );
}
