export default function CandidatesTable({
  candidates,
  ordering,
  onToggleSort,
  onToggleMark,
  onViewProfile,
  updatingIds,
}) {
  if (!candidates.length) {
    return (
      <div className="empty-state">
        <p>No matching candidates found for the current filter.</p>
      </div>
    );
  }

  const isDesc = ordering === "-match_percent";

  return (
    <div className="table-wrap">
      <table className="data-table">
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
            return (
              <tr key={person.id} className={person.marked ? "row-marked" : ""}>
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
                    Open profile ↗
                  </a>
                </td>
                <td>
                  <span className="match-pill">{Number(person.match_percent).toFixed(1)}%</span>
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
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => onViewProfile(person)}
                  >
                    View profile
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
