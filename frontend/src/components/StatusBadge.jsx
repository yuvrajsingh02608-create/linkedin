const LABELS = {
  pending: "Pending",
  processing: "Processing",
  done: "Done",
  failed: "Failed",
};

export default function StatusBadge({ status }) {
  const normalized = (status || "pending").toLowerCase();
  const label = LABELS[normalized] || normalized;

  return <span className={`status-badge status-${normalized}`}>{label}</span>;
}
