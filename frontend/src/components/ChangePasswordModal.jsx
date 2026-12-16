import { useState } from "react";
import { changePassword } from "../api";
import { Button, Input, Modal } from "./ui";

export default function ChangePasswordModal({ open, onClose }) {
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newPassword2, setNewPassword2] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");

    if (!oldPassword || !newPassword || !newPassword2) {
      setError("All password fields are required.");
      return;
    }
    if (newPassword !== newPassword2) {
      setError("New passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await changePassword({ oldPassword, newPassword, newPassword2 });
      setSuccess("Password updated successfully.");
      setOldPassword("");
      setNewPassword("");
      setNewPassword2("");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal open={open} title="Change Password" titleId="chg-pw-title" onClose={onClose}>
      <div aria-live="polite">
        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}
        {success && (
          <div className="alert alert-success" role="status">
            {success}
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="form-stack" noValidate>
        <Input
          id="old-pw"
          label="Current password"
          type="password"
          autoComplete="current-password"
          value={oldPassword}
          onChange={(e) => setOldPassword(e.target.value)}
          disabled={submitting}
        />
        <Input
          id="new-pw"
          label="New password"
          type="password"
          autoComplete="new-password"
          value={newPassword}
          onChange={(e) => setNewPassword(e.target.value)}
          disabled={submitting}
        />
        <Input
          id="new-pw2"
          label="Confirm new password"
          type="password"
          autoComplete="new-password"
          value={newPassword2}
          onChange={(e) => setNewPassword2(e.target.value)}
          disabled={submitting}
        />
        <div className="dialog-actions">
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Close
          </Button>
          <Button type="submit" variant="primary" loading={submitting}>
            {submitting ? "Updating..." : "Update password"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
