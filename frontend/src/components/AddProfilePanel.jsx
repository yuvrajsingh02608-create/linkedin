import { useEffect, useState } from "react";
import {
  addManualCandidate,
  bulkAddManualCandidates,
  updateManualCandidate,
} from "../api";
import { Button, Input } from "./ui";

function parseBulkLines(rawText) {
  const lines = rawText
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);

  return lines.map((raw, idx) => {
    const parts = raw.split("|").map((p) => p.trim());
    if (parts.length < 2 || !parts[0] || !parts[1]) {
      return {
        line: idx + 1,
        raw,
        valid: false,
        error: "Expected format: name | profile URL | headline | skills",
      };
    }
    try {
      const parsed = new URL(parts[1]);
      if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
        throw new Error("URL must start with http:// or https://");
      }
    } catch {
      return {
        line: idx + 1,
        raw,
        valid: false,
        error: "Invalid profile URL",
      };
    }
    return {
      line: idx + 1,
      raw,
      valid: true,
      name: parts[0],
      profile_url: parts[1],
      headline: parts[2] || "",
      skills: parts[3]
        ? parts[3]
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean)
        : [],
    };
  });
}

export default function AddProfilePanel({
  jobId,
  initialMode = "single",
  editingCandidate = null,
  onSaved,
  onCancel,
}) {
  const isEditing = Boolean(editingCandidate);
  const [mode, setMode] = useState(initialMode); // "single" | "bulk"

  const [profileUrl, setProfileUrl] = useState("");
  const [name, setName] = useState("");
  const [headline, setHeadline] = useState("");
  const [company, setCompany] = useState("");
  const [location, setLocation] = useState("");
  const [skillsText, setSkillsText] = useState("");
  const [summary, setSummary] = useState("");

  const [bulkText, setBulkText] = useState("");
  const [bulkPreview, setBulkPreview] = useState(null);

  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!editingCandidate) {
      setMode(initialMode);
    }
  }, [initialMode, editingCandidate]);

  useEffect(() => {
    if (editingCandidate) {
      setMode("single");
      setProfileUrl(editingCandidate.profile_url || "");
      setName(editingCandidate.name || "");
      setHeadline(editingCandidate.headline || "");
      setCompany(editingCandidate.company || "");
      setLocation(editingCandidate.location || "");
      setSkillsText(
        Array.isArray(editingCandidate.skills)
          ? editingCandidate.skills.join(", ")
          : ""
      );
      setSummary(editingCandidate.summary || "");
      setError("");
    }
  }, [editingCandidate]);

  async function handleSingleSubmit(e) {
    e.preventDefault();
    setError("");
    if (!profileUrl.trim() || !name.trim()) {
      setError("Profile URL and Name are required.");
      return;
    }

    const payload = {
      profile_url: profileUrl.trim(),
      name: name.trim(),
      headline: headline.trim(),
      company: company.trim(),
      location: location.trim(),
      skills: skillsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      summary: summary.trim().slice(0, 300),
    };

    setSubmitting(true);
    try {
      if (isEditing) {
        await updateManualCandidate(editingCandidate.id, payload);
        onSaved("Profile updated.");
      } else {
        await addManualCandidate(jobId, payload);
        onSaved(`Added "${payload.name}" to results.`);
      }
    } catch (err) {
      const data = err.response?.data;
      if (data && typeof data === "object") {
        const firstKey = Object.keys(data)[0];
        const msg = Array.isArray(data[firstKey]) ? data[firstKey][0] : data[firstKey];
        setError(String(msg || "Could not save profile."));
      } else {
        setError("Could not save profile.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  function handlePreviewBulk() {
    setError("");
    const parsed = parseBulkLines(bulkText);
    if (!parsed.length) {
      setError("Paste at least one line in format: name | profile URL | headline | skills");
      setBulkPreview(null);
      return;
    }
    setBulkPreview(parsed);
  }

  async function handleBulkSave() {
    setError("");
    setSubmitting(true);
    try {
      const res = await bulkAddManualCandidates(jobId, bulkText);
      if (res.errors && res.errors.length > 0 && (!res.created || res.created.length === 0)) {
        setError(res.errors.map((e) => `Line ${e.line}: ${e.error}`).join(" | "));
        return;
      }
      if (res.errors && res.errors.length > 0) {
        setError(
          `Saved ${res.created.length}. Errors: ` +
            res.errors.map((e) => `Line ${e.line}: ${e.error}`).join(" | ")
        );
      }
      onSaved(`Added ${res.created?.length || 0} profile(s).`);
    } catch (err) {
      const data = err.response?.data;
      if (data?.errors?.length) {
        setError(data.errors.map((e) => `Line ${e.line}: ${e.error}`).join(" | "));
      } else {
        setError(data?.detail || "Bulk import failed.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="add-profile-card" aria-label={isEditing ? "Edit profile" : "Add profile"}>
      <div className="add-profile-header">
        <h2 className="assist-panel-title">
          {isEditing ? `Edit Profile: ${editingCandidate.name}` : "Add Profile by Link"}
        </h2>
        {!isEditing && (
          <div className="mode-tabs">
            <Button
              variant={mode === "single" ? "primary" : "secondary"}
              size="sm"
              onClick={() => {
                setMode("single");
                setError("");
              }}
            >
              Single profile
            </Button>
            <Button
              variant={mode === "bulk" ? "primary" : "secondary"}
              size="sm"
              onClick={() => {
                setMode("bulk");
                setError("");
              }}
            >
              Paste several
            </Button>
          </div>
        )}
      </div>

      <div aria-live="polite">
        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}
      </div>

      {mode === "single" ? (
        <form onSubmit={handleSingleSubmit} className="add-profile-grid" noValidate>
          <Input
            id="manual-url"
            label="Profile URL *"
            type="url"
            placeholder="https://www.linkedin.com/in/username"
            value={profileUrl}
            onChange={(e) => setProfileUrl(e.target.value)}
            disabled={submitting}
            required
          />
          <Input
            id="manual-name"
            label="Name *"
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            disabled={submitting}
            required
          />
          <Input
            id="manual-headline"
            label="Headline"
            type="text"
            value={headline}
            onChange={(e) => setHeadline(e.target.value)}
            disabled={submitting}
          />
          <Input
            id="manual-company"
            label="Company"
            type="text"
            value={company}
            onChange={(e) => setCompany(e.target.value)}
            disabled={submitting}
          />
          <Input
            id="manual-location"
            label="Location"
            type="text"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            disabled={submitting}
          />
          <Input
            id="manual-skills"
            label="Skills (comma separated)"
            type="text"
            placeholder="Python, Django, PostgreSQL"
            value={skillsText}
            onChange={(e) => setSkillsText(e.target.value)}
            disabled={submitting}
          />
          <div className="form-field add-profile-full">
            <label htmlFor="manual-summary" className="form-label">
              Notes (max 300 chars)
            </label>
            <textarea
              id="manual-summary"
              className="form-control"
              rows={2}
              maxLength={300}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              disabled={submitting}
            />
          </div>
          <div className="add-profile-full add-profile-actions">
            <Button variant="secondary" size="sm" onClick={onCancel} disabled={submitting}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm" loading={submitting}>
              {submitting ? "Saving..." : isEditing ? "Save changes" : "Save profile"}
            </Button>
          </div>
        </form>
      ) : (
        <div className="bulk-panel">
          <p className="form-help">
            One person per line: <code>name | profile URL | headline | skills</code>
          </p>
          <label htmlFor="bulk-lines-input" className="sr-only">
            Paste candidate lines
          </label>
          <textarea
            id="bulk-lines-input"
            className="form-control"
            rows={4}
            placeholder="Aarav Mehta | https://www.linkedin.com/in/aarav-mehta | Senior Python Dev | Python, Django, AWS"
            value={bulkText}
            onChange={(e) => {
              setBulkText(e.target.value);
              setBulkPreview(null);
            }}
            disabled={submitting}
          />
          <div className="add-profile-actions">
            <Button variant="secondary" size="sm" onClick={onCancel} disabled={submitting}>
              Cancel
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={handlePreviewBulk}
              disabled={submitting}
            >
              Preview
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={handleBulkSave}
              loading={submitting}
              disabled={!bulkText.trim()}
            >
              {submitting ? "Saving..." : "Save all"}
            </Button>
          </div>

          {bulkPreview && (
            <div className="bulk-preview-list">
              {bulkPreview.map((row) => (
                <div
                  key={row.line}
                  className={`bulk-preview-row ${row.valid ? "bulk-valid" : "bulk-invalid"}`}
                >
                  <span>Line {row.line}:</span>
                  {row.valid ? (
                    <span>
                      <strong>{row.name}</strong> — {row.profile_url}
                      {row.headline ? ` (${row.headline})` : ""}
                    </span>
                  ) : (
                    <span className="bulk-error-text">{row.error}</span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
