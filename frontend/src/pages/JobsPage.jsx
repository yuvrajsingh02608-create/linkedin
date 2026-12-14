import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { deleteJob, getJobs } from "../api";
import ConfirmDialog from "../components/ConfirmDialog";
import JobsTable from "../components/JobsTable";

export default function JobsPage() {
  const navigate = useNavigate();
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [jobToDelete, setJobToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const fetchJobs = useCallback(async ({ silent = false } = {}) => {
    if (!silent) setLoading(true);
    try {
      const data = await getJobs();
      setJobs(data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load job searches.");
    } finally {
      if (!silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchJobs();
  }, [fetchJobs]);

  // Poll every 5 seconds while any job is pending or processing
  useEffect(() => {
    const hasActiveJobs = jobs.some(
      (j) => j.status === "pending" || j.status === "processing"
    );
    if (!hasActiveJobs) return undefined;

    const timer = setInterval(() => {
      fetchJobs({ silent: true });
    }, 5000);

    return () => clearInterval(timer);
  }, [jobs, fetchJobs]);

  async function handleConfirmDelete() {
    if (!jobToDelete) return;
    setDeleting(true);
    try {
      await deleteJob(jobToDelete.id);
      setJobs((prev) => prev.filter((j) => j.id !== jobToDelete.id));
      setJobToDelete(null);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to delete the job search.");
    } finally {
      setDeleting(false);
    }
  }

  return (
    <section className="page-card">
      <div className="page-header">
        <div>
          <h2 className="page-title">Past Searches</h2>
          <p className="page-subtitle">
            Upload a job description to discover and shortlist matching candidates.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => navigate("/jobs/new")}
        >
          Find people
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <div className="loading-state">Loading searches...</div>
      ) : (
        <JobsTable
          jobs={jobs}
          onOpenList={(id) => navigate(`/jobs/${id}/people`)}
          onRequestDelete={(job) => setJobToDelete(job)}
        />
      )}

      <ConfirmDialog
        open={Boolean(jobToDelete)}
        title="Delete search?"
        message={
          jobToDelete
            ? `This will permanently delete "${
                jobToDelete.title || jobToDelete.original_filename || `Job #${jobToDelete.id}`
              }", its uploaded JD file, and all found candidates.`
            : ""
        }
        busy={deleting}
        onCancel={() => setJobToDelete(null)}
        onConfirm={handleConfirmDelete}
      />
    </section>
  );
}
