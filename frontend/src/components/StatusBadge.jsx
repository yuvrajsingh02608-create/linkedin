import Spinner from "./ui/Spinner";
import { IconAlertCircle, IconCheck, IconClock } from "./ui/Icons";

const LABELS = {
  pending: "Pending",
  processing: "Processing",
  done: "Done",
  failed: "Failed",
};

export default function StatusBadge({ status }) {
  const normalized = (status || "pending").toLowerCase();
  const label = LABELS[normalized] || normalized;

  return (
    <span className={`status-badge status-${normalized}`}>
      {normalized === "processing" && <Spinner size={12} label="Processing" />}
      {normalized === "done" && <IconCheck size={12} />}
      {normalized === "pending" && <IconClock size={12} />}
      {normalized === "failed" && <IconAlertCircle size={12} />}
      <span>{label}</span>
    </span>
  );
}
