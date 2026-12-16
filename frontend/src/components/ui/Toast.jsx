import { IconAlertCircle, IconCheck, IconX } from "./Icons";

export default function Toast({ type = "info", message, onClose }) {
  return (
    <div className={`ui-toast ui-toast-${type}`} role={type === "error" ? "alert" : "status"}>
      <span className="ui-toast-icon">
        {type === "success" ? (
          <IconCheck size={16} />
        ) : type === "error" ? (
          <IconAlertCircle size={16} />
        ) : (
          <IconAlertCircle size={16} />
        )}
      </span>
      <span className="ui-toast-message">{message}</span>
      <button type="button" className="ui-toast-close" onClick={onClose} aria-label="Dismiss notification">
        <IconX size={14} />
      </button>
    </div>
  );
}
