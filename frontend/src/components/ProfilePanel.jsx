import { getMatchBand } from "./CandidatesTable";
import { Badge, Button, SidePanel, Skeleton } from "./ui";
import { IconExternalLink, IconX } from "./ui/Icons";

const FALLBACK = "Not publicly available";

function getInitials(name) {
  const parts = String(name || "")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (!parts.length) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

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
  const skills = Array.isArray(candidate?.skills) ? candidate.skills : [];
  const score = Math.max(0, Math.min(100, Number(candidate?.match_percent) || 0));
  const { band, label } = getMatchBand(score);
  const isMock =
    candidate?.source && String(candidate.source).toLowerCase().includes("mock");

  return (
    <SidePanel
      open={Boolean(candidate)}
      labelledBy="profile-panel-title"
      onClose={onClose}
    >
      {candidate && (
        <>
          <div className="profile-panel-header">
            <div className="profile-panel-identity">
              <span className="initials-avatar" aria-hidden="true">
                {getInitials(candidate.name)}
              </span>
              <div>
                <p className="profile-panel-kicker">Public Professional Profile</p>
                <h2 id="profile-panel-title" className="profile-panel-title">
                  {candidate.name || FALLBACK}
                </h2>
              </div>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={onClose}
              aria-label="Close profile panel"
            >
              <IconX size={15} />
              <span>Close</span>
            </Button>
          </div>

          {loading ? (
            <div className="profile-panel-body">
              <Skeleton rows={5} height={22} />
            </div>
          ) : (
            <div className="profile-panel-body">
              <div className="profile-match-banner">
                <div className="profile-match-top">
                  <span>Match score ({label})</span>
                  <strong className={`match-pill match-pill-${band}`}>{score.toFixed(1)}%</strong>
                </div>
                <div className="match-bar-track match-bar-track-lg" aria-hidden="true">
                  <div
                    className={`match-bar-fill match-bar-${band}`}
                    style={{ width: `${score}%` }}
                  />
                </div>
              </div>

              <dl className="profile-dl">
                <ProfileField label="Headline" value={candidate.headline} />
                <ProfileField label="Company" value={candidate.company} />
                <ProfileField label="Location" value={candidate.location} />
                <ProfileField label="Summary" value={candidate.summary} />

                <div className="profile-field">
                  <dt className="profile-field-label">Source</dt>
                  <dd className="profile-field-value">
                    {candidate.source ? (
                      <span className="source-badge-row">
                        <Badge tone={isMock ? "warning" : "info"}>
                          {isMock ? "Demo data" : candidate.source}
                        </Badge>
                      </span>
                    ) : (
                      <span className="profile-field-empty">{FALLBACK}</span>
                    )}
                  </dd>
                </div>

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
              <span>Open profile</span>
              <IconExternalLink size={14} />
            </a>
          </div>
        </>
      )}
    </SidePanel>
  );
}
