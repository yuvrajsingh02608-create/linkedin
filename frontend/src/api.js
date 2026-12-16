import axios from "axios";

const api = axios.create({
  baseURL: "/api",
  withCredentials: true,
  xsrfCookieName: "csrftoken",
  xsrfHeaderName: "X-CSRFToken",
});

let unauthorizedHandler = null;

export function setUnauthorizedHandler(fn) {
  unauthorizedHandler = fn;
}

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status;
    const url = error.config?.url || "";
    const isAuthCheck =
      url.includes("/auth/me/") ||
      url.includes("/auth/login/") ||
      url.includes("/auth/register/");

    if (status === 401 && !isAuthCheck && unauthorizedHandler) {
      unauthorizedHandler();
    }
    return Promise.reject(error);
  }
);

export async function fetchCsrfCookie() {
  await api.get("/auth/csrf/");
}

export async function getAuthConfig() {
  const { data } = await api.get("/auth/config/");
  return data;
}

export async function getMe() {
  const { data } = await api.get("/auth/me/");
  return data;
}

export async function loginUser({ username, password }) {
  await fetchCsrfCookie();
  const { data } = await api.post("/auth/login/", { username, password });
  return data;
}

export async function registerUser({ username, email, password, password2 }) {
  await fetchCsrfCookie();
  const { data } = await api.post("/auth/register/", {
    username,
    email,
    password,
    password2,
  });
  return data;
}

export async function logoutUser() {
  await fetchCsrfCookie();
  await api.post("/auth/logout/");
}

export async function changePassword({ oldPassword, newPassword, newPassword2 }) {
  await fetchCsrfCookie();
  const { data } = await api.post("/auth/change-password/", {
    old_password: oldPassword,
    new_password: newPassword,
    new_password2: newPassword2,
  });
  return data;
}

export async function getJobs() {
  const { data } = await api.get("/jobs/");
  return data;
}

export async function getJob(jobId) {
  const { data } = await api.get(`/jobs/${jobId}/`);
  return data;
}

export async function createJob({ country, jdFile }) {
  await fetchCsrfCookie();
  const formData = new FormData();
  formData.append("country", country);
  formData.append("jd_file", jdFile);
  const { data } = await api.post("/jobs/", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function deleteJob(jobId) {
  await fetchCsrfCookie();
  await api.delete(`/jobs/${jobId}/`);
}

export async function getJobCandidates(
  jobId,
  { markedOnly = false, ordering = "-match_percent" } = {}
) {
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
  await fetchCsrfCookie();
  const { data } = await api.patch(`/candidates/${candidateId}/`, { marked });
  return data;
}

export async function addManualCandidate(jobId, payload) {
  await fetchCsrfCookie();
  const { data } = await api.post(`/jobs/${jobId}/candidates/`, payload);
  return data;
}

export async function bulkAddManualCandidates(jobId, text) {
  await fetchCsrfCookie();
  const { data } = await api.post(`/jobs/${jobId}/candidates/bulk/`, { text });
  return data;
}

export async function updateManualCandidate(candidateId, payload) {
  await fetchCsrfCookie();
  const { data } = await api.patch(`/candidates/${candidateId}/`, payload);
  return data;
}

export async function deleteManualCandidate(candidateId) {
  await fetchCsrfCookie();
  await api.delete(`/candidates/${candidateId}/`);
}

export default api;
