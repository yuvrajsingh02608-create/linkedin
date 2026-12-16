import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { deleteJob, getJobs } from "../api";
import ConfirmDialog from "../components/ConfirmDialog";
import JobsTable from "../components/JobsTable";
import { Button, Card, Skeleton } from "../components/ui";
import { IconPlus, IconSearch } from "../components/ui/Icons";
import { useToast } from "../context/ToastContext";

const STATUS_FILTERS = [
  { id: "all", label: "All" },
  { id: "pending", label: "Pending" },
  { id: "processing", label: "Processing" },
  { id: "done", label: "Done" },
  { id: "failed", label: "Failed" },
];

const PAGE_SIZE = 10;

export default function JobsPage() {
  const navigate = useNavigate();
  const { showToast } = useToast();
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [jobToDelete, setJobToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [sortOrder, setSortOrder] = useState("newest");
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);

  useEffect(() => {
    document.title = "Searches · Talent Finder";
  }, []);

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

  const filteredJobs = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const list = jobs.filter((job) => {
      if (statusFilter !== "all" && (job.status || "").toLowerCase() !== statusFilter) {
        return false;
      }
      if (!q) return true;
      const haystack = `${job.title || ""} ${job.original_filename || ""} ${job.country || ""} ${
        job.id
      }`.toLowerCase();
      return haystack.includes(q);
    });

    return [...list].sort((a, b) => {
      const ta = new Date(a.created_at || 0).getTime();
      const tb = new Date(b.created_at || 0).getTime();
      return sortOrder === "newest" ? tb - ta : ta - tb;
    });
  }, [jobs, searchQuery, statusFilter, sortOrder]);

  const visibleJobs = filteredJobs.slice(0, visibleCount);
  const hasMore = filteredJobs.length > visibleCount;

  async function handleConfirmDelete() {
    if (!jobToDelete) return;
    setDeleting(true);
    const label =
      jobToDelete.title || jobToDelete.original_filename || `Job #${jobToDelete.id}`;
    try {
      await deleteJob(jobToDelete.id);
      setJobs((prev) => prev.filter((j) => j.id !== jobToDelete.id));
      setJobToDelete(null);
      showToast({ type: "success", message: `Deleted "${label}".` });
    } catch (err) {
      const msg = err.response?.data?.detail || "Failed to delete the job search.";
      setError(msg);
      showToast({ type: "error", message: msg });
    } finally {
      setDeleting(false);
    }
  }

  return (
    <Card>
      <div className="page-header">
        <div>
          <h1 className="page-title">Searches</h1>
          <p className="page-subtitle">
            Upload a job description to discover and shortlist matching candidates.
          </p>
        </div>
        <Button variant="primary" onClick={() => navigate("/jobs/new")}>
          <IconPlus size={16} />
          <span>Find people</span>
        </Button>
      </div>

      {error && (
        <div className="alert alert-error alert-with-action" role="alert">
          <span>{error}</span>
          <Button variant="secondary" size="sm" onClick={() => fetchJobs()}>
            Retry
          </Button>
        </div>
      )}

      {jobs.length > 0 && (
        <div className="jobs-controls">
          <div className="jobs-search-box">
            <IconSearch size={15} />
            <label htmlFor="jobs-search-input" className="sr-only">
              Search past searches
            </label>
            <input
              id="jobs-search-input"
              type="search"
              className="form-control jobs-search-input"
              placeholder="Search by job title or country..."
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setVisibleCount(PAGE_SIZE);
              }}
            />
          </div>

          <div className="jobs-filter-bar">
            <div className="filter-chips" role="group" aria-label="Filter by status">
              {STATUS_FILTERS.map((f) => (
                <button
                  key={f.id}
                  type="button"
                  className={`filter-chip ${statusFilter === f.id ? "filter-chip-active" : ""}`}
                  aria-pressed={statusFilter === f.id}
                  onClick={() => {
                    setStatusFilter(f.id);
                    setVisibleCount(PAGE_SIZE);
                  }}
                >
                  {f.label}
                </button>
              ))}
            </div>

            <div className="jobs-sort-wrap">
              <label htmlFor="jobs-sort-select" className="sr-only">
                Sort searches
              </label>
              <select
                id="jobs-sort-select"
                className="form-control form-control-sm"
                value={sortOrder}
                onChange={(e) => setSortOrder(e.target.value)}
              >
                <option value="newest">Newest first</option>
                <option value="oldest">Oldest first</option>
              </select>
            </div>
          </div>
        </div>
      )}

      {loading ? (
        <Skeleton rows={5} height={42} />
      ) : (
        <>
          <JobsTable
            jobs={visibleJobs}
            hasActiveFilter={Boolean(searchQuery.trim() || statusFilter !== "all")}
            onOpenList={(id) => navigate(`/jobs/${id}/people`)}
            onRequestDelete={(job) => setJobToDelete(job)}
            onStartNew={() => navigate("/jobs/new")}
          />

          {hasMore && (
            <div className="load-more-wrap">
              <Button
                variant="secondary"
                onClick={() => setVisibleCount((prev) => prev + PAGE_SIZE)}
              >
                Load more ({filteredJobs.length - visibleCount} remaining)
              </Button>
            </div>
          )}
        </>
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
    </Card>
  );
}
