/**
 * Unified RESTful API client for the New Energy Station Monitoring Dashboard.
 */
const StationAPI = (() => {
  const BASE = "/api/v1";

  async function request(path, options = {}) {
    const res = await fetch(`${BASE}${path}`, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}: ${path}`);
    }
    const payload = await res.json();
    if (payload.code !== 0) {
      throw new Error(payload.message || "API Error");
    }
    return payload.data;
  }

  return {
    getHealth: () => request("/health"),
    getOverviewKpi: () => request("/overview/kpi"),
    getPowerTrend: (range = "24h") => request(`/power/trend?range=${encodeURIComponent(range)}`),
    getElectricalRealtime: (deviceId = "", limit = 24) => {
      const qs = new URLSearchParams({ limit: String(limit) });
      if (deviceId) qs.set("device_id", deviceId);
      return request(`/electrical/realtime?${qs.toString()}`);
    },
    getDevices: (deviceType = "", status = "") => {
      const qs = new URLSearchParams();
      if (deviceType) qs.set("device_type", deviceType);
      if (status) qs.set("status", status);
      const q = qs.toString();
      return request(`/devices${q ? "?" + q : ""}`);
    },
    getDeviceStatusSummary: () => request("/devices/status-summary"),
    getDeviceDetail: (deviceId) => request(`/devices/${encodeURIComponent(deviceId)}`),
    getEnvironmentMetrics: () => request("/environment/metrics"),
    getAlarms: (status = "", level = "", limit = 30) => {
      const qs = new URLSearchParams({ limit: String(limit) });
      if (status) qs.set("status", status);
      if (level) qs.set("level", level);
      return request(`/alarms?${qs.toString()}`);
    },
    ackAlarm: (alarmId, operator = "运维值班员") =>
      request(`/alarms/${alarmId}/ack`, {
        method: "POST",
        body: JSON.stringify({ operator }),
      }),
    getPipelineStats: () => request("/pipeline/stats"),
    triggerIngest: (sourceName = "dashboard_manual_sync", dirtyRatio = 0.15) =>
      request("/pipeline/ingest", {
        method: "POST",
        body: JSON.stringify({ source_name: sourceName, dirty_ratio: dirtyRatio }),
      }),
  };
})();
