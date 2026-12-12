/**
 * Unified RESTful API client for the Industrial SCADA Station Monitoring Platform.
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

  function buildQuery(params) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
    });
    const str = qs.toString();
    return str ? `?${str}` : "";
  }

  return {
    getHealth: () => request("/health"),
    getStations: () => request("/stations"),
    getOverviewKpi: (stationId = "") => request(`/overview/kpi${buildQuery({ station_id: stationId })}`),
    getPowerTrend: (range = "24h", stationId = "") =>
      request(`/power/trend${buildQuery({ range, station_id: stationId })}`),
    getElectricalRealtime: (deviceId = "", stationId = "", limit = 24) =>
      request(`/electrical/realtime${buildQuery({ device_id: deviceId, station_id: stationId, limit })}`),
    getDevices: (stationId = "", deviceType = "", status = "") =>
      request(`/devices${buildQuery({ station_id: stationId, device_type: deviceType, status })}`),
    getDeviceStatusSummary: (stationId = "") =>
      request(`/devices/status-summary${buildQuery({ station_id: stationId })}`),
    getDeviceDetail: (deviceId) => request(`/devices/${encodeURIComponent(deviceId)}`),
    getEnvironmentMetrics: (stationId = "") =>
      request(`/environment/metrics${buildQuery({ station_id: stationId })}`),
    getAlarms: (stationId = "", status = "", level = "", limit = 30) =>
      request(`/alarms${buildQuery({ station_id: stationId, status, level, limit })}`),
    ackAlarm: (alarmId, operator, resolutionNote) =>
      request(`/alarms/${alarmId}/ack`, {
        method: "POST",
        body: JSON.stringify({ operator, resolution_note: resolutionNote }),
      }),
    getPipelineStats: () => request("/pipeline/stats"),
    getPipelineSamples: (status = "", limit = 16) =>
      request(`/pipeline/samples${buildQuery({ status, limit })}`),
    triggerIngest: (sourceName = "gateway_frame_replay", dirtyRatio = 0.16) =>
      request("/pipeline/ingest", {
        method: "POST",
        body: JSON.stringify({ source_name: sourceName, dirty_ratio: dirtyRatio }),
      }),
    getExportUrl: (stationId = "") => `${BASE}/reports/export${buildQuery({ station_id: stationId })}`,
  };
})();
