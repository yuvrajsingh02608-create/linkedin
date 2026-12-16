import Modal from "./Modal";
import Button from "./Button";

export default function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Delete",
  cancelLabel = "Cancel",
  busy = false,
  onConfirm,
  onCancel,
}) {
  return (
    <Modal open={open} title={title} titleId="dialog-title" onClose={onCancel}>
      <p className="dialog-message">{message}</p>
      <div className="dialog-actions">
        <Button variant="secondary" onClick={onCancel} disabled={busy}>
          {cancelLabel}
        </Button>
        <Button variant="danger" onClick={onConfirm} loading={busy}>
          {busy ? "Deleting..." : confirmLabel}
        </Button>
      </div>
    </Modal>
  );
}
