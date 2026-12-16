import { IconEmptySearch } from "./Icons";

export default function EmptyState({
  title,
  description,
  action = null,
  illustration = <IconEmptySearch />,
}) {
  return (
    <div className="empty-state">
      <div className="empty-state-illustration">{illustration}</div>
      {title && <h3 className="empty-state-title">{title}</h3>}
      {description && <p className="empty-state-desc">{description}</p>}
      {action && <div className="empty-state-action">{action}</div>}
    </div>
  );
}
