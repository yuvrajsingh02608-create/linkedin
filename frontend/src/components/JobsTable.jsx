import StatusBadge from "./StatusBadge";

export default function JobsTable({ jobs, onOpenList, onRequestDelete }) {
  if (!jobs.length) {
    return (
      <div className="empty-state">
        <p>No searches yet. Click Find people to start.</p>
      </div>
    );
  }

  return (
    <div className="table-wrap">
      <table className="data-table">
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
          {jobs.map((job, index) => (
            <tr key={job.id}>
              <td>{index + 1}</td>
              <td>
                <div className="job-title-cell">
                  <span className="job-title-main">
                    {job.title || job.original_filename || "Processing JD..."}
                  </span>
                  <span className="job-country-sub">{job.country}</span>
                </div>
              </td>
              <td>
                <StatusBadge status={job.status} />
              </td>
              <td>{job.candidate_count ?? 0}</td>
              <td>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => onOpenList(job.id)}
                >
                  Show the list
                </button>
              </td>
              <td className="mono">#{job.id}</td>
              <td>
                <button
                  type="button"
                  className="btn btn-danger-outline btn-sm"
                  onClick={() => onRequestDelete(job)}
                >
                  Delete
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
