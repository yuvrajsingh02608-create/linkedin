import { Button, EmptyState, Table } from "./ui";
import { IconExternalLink, IconTrash } from "./ui/Icons";

export function getMatchBand(percent) {
  const val = Number(percent) || 0;
  if (val >= 70) return { band: "high", label: "Strong match" };
  if (val >= 40) return { band: "mid", label: "Moderate match" };
  return { band: "low", label: "Low match" };
}

export default function CandidatesTable({
  candidates,
  ordering,
  selectedCandidateId,
  onToggleSort,
  onToggleMark,
  onViewProfile,
  onEditCandidate,
  onDeleteCandidate,
  updatingIds,
}) {
  if (!candidates.length) {
    return (
      <EmptyState
        title="No matching candidates"
        description="No matching candidates found for the current filter."
      />
    );
  }

  const isDesc = ordering === "-match_percent";

  return (
    <>
      <div className="desktop-table-only">
        <Table stickyHeader>
          <thead>
            <tr>
              <th>Name</th>
              <th>Profile link</th>
              <th>
                <button
                  type="button"
                  className="sort-header-btn"
                  onClick={onToggleSort}
                  title="Sort by Match %"
                >
                  Match % {isDesc ? "↓" : "↑"}
                </button>
              </th>
              <th>Mark</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {candidates.map((person) => {
              const isUpdating = updatingIds.has(person.id);
              const isSelected = selectedCandidateId === person.id;
              const score = Math.max(0, Math.min(100, Number(person.match_percent) || 0));
              const { band, label } = getMatchBand(score);
              return (
                <tr
                  key={person.id}
                  className={`${person.marked ? "row-marked" : ""} ${
                    isSelected ? "row-selected" : ""
                  }`.trim()}
                >
                  <td>
                    <div className="candidate-name-cell">
                      <span className="candidate-name">{person.name}</span>
                      {person.headline && (
                        <span className="candidate-headline">{person.headline}</span>
                      )}
                    </div>
                  </td>
                  <td>
                    <a
                      href={person.profile_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="profile-link"
                    >
                      <span>Open profile</span>
                      <IconExternalLink size={13} />
                    </a>
                  </td>
                  <td>
                    <div className="match-cell" aria-label={`${score.toFixed(1)}% (${label})`}>
                      <span className={`match-pill match-pill-${band}`}>
                        {score.toFixed(1)}%
                      </span>
                      <div className="match-bar-track" aria-hidden="true">
                        <div
                          className={`match-bar-fill match-bar-${band}`}
                          style={{ width: `${score}%` }}
                        />
                      </div>
                      <span className="sr-only">{label}</span>
                    </div>
                  </td>
                  <td>
                    <label className="mark-checkbox-label">
                      <input
                        type="checkbox"
                        checked={Boolean(person.marked)}
                        disabled={isUpdating}
                        onChange={(e) => onToggleMark(person.id, e.target.checked)}
                        aria-label={`Mark ${person.name}`}
                      />
                      <span>{person.marked ? "Shortlisted" : "Mark"}</span>
                    </label>
                  </td>
                  <td>
                    <div className="row-action-group">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => onViewProfile(person)}
                      >
                        View profile
                      </Button>
                      {person.source === "Manual (LinkedIn link)" && (
                        <>
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => onEditCandidate(person)}
                          >
                            Edit
                          </Button>
                          <Button
                            variant="danger-outline"
                            size="sm"
                            onClick={() => onDeleteCandidate(person)}
                          >
                            <IconTrash size={13} />
                            <span>Delete</span>
                          </Button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </Table>
      </div>

      <div className="mobile-cards-only" aria-label="Candidate cards">
        {candidates.map((person) => {
          const isUpdating = updatingIds.has(person.id);
          const score = Math.max(0, Math.min(100, Number(person.match_percent) || 0));
          const { band, label } = getMatchBand(score);
          return (
            <article
              key={person.id}
              className={`mobile-record-card ${person.marked ? "row-marked" : ""}`}
            >
              <div className="mobile-record-top">
                <h3 className="mobile-record-title">{person.name}</h3>
                <span className={`match-pill match-pill-${band}`} aria-label={`${score.toFixed(1)}% (${label})`}>
                  {score.toFixed(1)}%
                </span>
              </div>
              {person.headline && <p className="candidate-headline">{person.headline}</p>}
              <div className="match-bar-track" aria-hidden="true">
                <div
                  className={`match-bar-fill match-bar-${band}`}
                  style={{ width: `${score}%` }}
                />
              </div>
              <div className="mobile-record-actions">
                <label className="mark-checkbox-label">
                  <input
                    type="checkbox"
                    checked={Boolean(person.marked)}
                    disabled={isUpdating}
                    onChange={(e) => onToggleMark(person.id, e.target.checked)}
                    aria-label={`Mark ${person.name}`}
                  />
                  <span>{person.marked ? "Shortlisted" : "Mark"}</span>
                </label>
                <a
                  href={person.profile_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="profile-link"
                >
                  <span>Open profile</span>
                  <IconExternalLink size={13} />
                </a>
                <Button variant="secondary" size="sm" onClick={() => onViewProfile(person)}>
                  View profile
                </Button>
              </div>
              {person.source === "Manual (LinkedIn link)" && (
                <div className="mobile-record-actions">
                  <Button variant="secondary" size="sm" onClick={() => onEditCandidate(person)}>
                    Edit
                  </Button>
                  <Button
                    variant="danger-outline"
                    size="sm"
                    onClick={() => onDeleteCandidate(person)}
                  >
                    Delete
                  </Button>
                </div>
              )}
            </article>
          );
        })}
      </div>
    </>
  );
}
