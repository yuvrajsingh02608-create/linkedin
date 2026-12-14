import axios from "axios";

const api = axios.create({
  baseURL: "/api",
});

export async function getJobs() {
  const { data } = await api.get("/jobs/");
  return data;
}

export async function getJob(jobId) {
  const { data } = await api.get(`/jobs/${jobId}/`);
  return data;
}

export async function createJob({ country, jdFile }) {
  const formData = new FormData();
  formData.append("country", country);
  formData.append("jd_file", jdFile);
  const { data } = await api.post("/jobs/", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function deleteJob(jobId) {
  await api.delete(`/jobs/${jobId}/`);
}

export async function getJobCandidates(jobId, { markedOnly = false, ordering = "-match_percent" } = {}) {
  const params = {};
  if (markedOnly) {
    params.marked = "true";
  }
  if (ordering) {
    params.ordering = ordering;
  }
  const { data } = await api.get(`/jobs/${jobId}/candidates/`, { params });
  return data;
}

export async function getCandidate(candidateId) {
  const { data } = await api.get(`/candidates/${candidateId}/`);
  return data;
}

export async function updateCandidateMark(candidateId, marked) {
  const { data } = await api.patch(`/candidates/${candidateId}/`, { marked });
  return data;
}

export default api;
