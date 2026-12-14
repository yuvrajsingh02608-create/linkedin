import { useEffect, useRef } from "react";

const FALLBACK = "Not publicly available";

function ProfileField({ label, value }) {
  const hasValue = Boolean(value && String(value).trim());
  return (
    <div className="profile-field">
      <dt className="profile-field-label">{label}</dt>
      <dd className={hasValue ? "profile-field-value" : "profile-field-empty"}>
        {hasValue ? value : FALLBACK}
      </dd>
    </div>
  );
}

export default function ProfilePanel({ candidate, loading, onClose }) {
  const panelRef = useRef(null);
  const closeBtnRef = useRef(null);
  const previousFocusRef = useRef(null);

  useEffect(() => {
    if (!candidate) return undefined;

    previousFocusRef.current = document.activeElement;
    closeBtnRef.current?.focus();

    function handleKeyDown(e) {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
        return;
      }

      if (e.key === "Tab" && panelRef.current) {
        const focusable = panelRef.current.querySelectorAll(
          'a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])'
        );
        if (!focusable.length) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];

        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      if (previousFocusRef.current && typeof previousFocusRef.current.focus === "function") {
        previousFocusRef.current.focus();
      }
    };
  }, [candidate, onClose]);

  if (!candidate) return null;

  const skills = Array.isArray(candidate.skills) ? candidate.skills : [];

  return (
    <div
      className="profile-panel-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <aside
        ref={panelRef}
        className="profile-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="profile-panel-title"
      >
        <div className="profile-panel-header">
          <div>
            <p className="profile-panel-kicker">Public Professional Profile</p>
            <h3 id="profile-panel-title" className="profile-panel-title">
              {candidate.name || FALLBACK}
            </h3>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onClose}
            aria-label="Close profile panel"
          >
            Close
          </button>
        </div>

        {loading ? (
          <div className="loading-state">Loading profile...</div>
        ) : (
          <div className="profile-panel-body">
            <div className="profile-match-banner">
              <span>Match score</span>
              <strong>{Number(candidate.match_percent).toFixed(1)}%</strong>
            </div>

            <dl className="profile-dl">
              <ProfileField label="Headline" value={candidate.headline} />
              <ProfileField label="Company" value={candidate.company} />
              <ProfileField label="Location" value={candidate.location} />
              <ProfileField label="Summary" value={candidate.summary} />
              <ProfileField label="Source" value={candidate.source} />

              <div className="profile-field">
                <dt className="profile-field-label">Skills</dt>
                <dd className="profile-field-value">
                  {skills.length > 0 ? (
                    <div className="skills-row">
                      {skills.map((skill) => (
                        <span key={skill} className="skill-chip">
                          {skill}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <span className="profile-field-empty">{FALLBACK}</span>
                  )}
                </dd>
              </div>
            </dl>
          </div>
        )}

        <div className="profile-panel-footer">
          <a
            href={candidate.profile_url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-primary"
          >
            Open profile ↗
          </a>
        </div>
      </aside>
    </div>
  );
}
