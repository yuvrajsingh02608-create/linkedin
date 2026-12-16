import StatusBadge from "./StatusBadge";
import { Button, EmptyState, Table, Tooltip } from "./ui";
import { IconTrash } from "./ui/Icons";

export function formatRelativeDate(isoDate) {
  if (!isoDate) return "—";
  const date = new Date(isoDate);
  if (Number.isNaN(date.getTime())) return "—";
  const diffSec = Math.round((Date.now() - date.getTime()) / 1000);
  if (diffSec < 60) return "Just now";
  const diffMin = Math.round(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.round(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDay = Math.round(diffHr / 24);
  if (diffDay < 30) return `${diffDay}d ago`;
  return date.toLocaleDateString();
}

export default function JobsTable({
  jobs,
  hasActiveFilter = false,
  onOpenList,
  onRequestDelete,
  onStartNew,
}) {
  if (!jobs.length) {
    if (hasActiveFilter) {
      return (
        <EmptyState
          title="No matching searches"
          description="Try clearing your search query or changing the status filter."
        />
      );
    }
    return (
      <EmptyState
        title="No searches yet"
        description="No searches yet. Click Find people to start."
        action={
          onStartNew && (
            <Button variant="primary" onClick={onStartNew}>
              Start your first search
            </Button>
          )
        }
      />
    );
  }

  return (
    <>
      <div className="desktop-table-only">
        <Table stickyHeader>
          <thead>
            <tr>
              <th>SL no</th>
              <th>Job title</th>
              <th>Status</th>
              <th>Number of persons found</th>
              <th>Show the list</th>
              <th>Job id</th>
              <th>Delete</th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((job, index) => {
              const title = job.title || job.original_filename || "Processing JD...";
              const exactDate = job.created_at ? new Date(job.created_at).toLocaleString() : "";
              return (
                <tr key={job.id}>
                  <td>{index + 1}</td>
                  <td>
                    <div className="job-title-cell">
                      <span className="job-title-main">{title}</span>
                      <div className="job-meta-sub">
                        <span className="job-country-sub">{job.country}</span>
                        {job.created_at && (
                          <Tooltip text={exactDate}>
                            <span className="job-date-sub">
                              · {formatRelativeDate(job.created_at)}
                            </span>
                          </Tooltip>
                        )}
                      </div>
                    </div>
                  </td>
                  <td>
                    <StatusBadge status={job.status} />
                  </td>
                  <td>{job.candidate_count ?? 0}</td>
                  <td>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => onOpenList(job.id)}
                    >
                      Show the list
                    </Button>
                  </td>
                  <td className="mono">#{job.id}</td>
                  <td>
                    <Button
                      variant="danger-outline"
                      size="sm"
                      onClick={() => onRequestDelete(job)}
                    >
                      <IconTrash size={14} />
                      <span>Delete</span>
                    </Button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </Table>
      </div>

      <div className="mobile-cards-only" aria-label="Search cards">
        {jobs.map((job, index) => {
          const title = job.title || job.original_filename || "Processing JD...";
          const exactDate = job.created_at ? new Date(job.created_at).toLocaleString() : "";
          return (
            <article key={job.id} className="mobile-record-card">
              <div className="mobile-record-top">
                <span className="mono mobile-record-id">
                  #{index + 1} · Job #{job.id}
                </span>
                <StatusBadge status={job.status} />
              </div>
              <h3 className="mobile-record-title">{title}</h3>
              <div className="mobile-record-meta">
                <span>{job.country}</span>
                <span>{job.candidate_count ?? 0} found</span>
                {job.created_at && (
                  <Tooltip text={exactDate}>
                    <span>{formatRelativeDate(job.created_at)}</span>
                  </Tooltip>
                )}
              </div>
              <div className="mobile-record-actions">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => onOpenList(job.id)}
                >
                  Show the list
                </Button>
                <Button
                  variant="danger-outline"
                  size="sm"
                  onClick={() => onRequestDelete(job)}
                >
                  <IconTrash size={14} />
                  <span>Delete</span>
                </Button>
              </div>
            </article>
          );
        })}
      </div>
    </>
  );
}
