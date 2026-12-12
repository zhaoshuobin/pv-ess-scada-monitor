/**
 * Main controller for the New Energy Station Real-Time Monitoring Dashboard.
 */
(() => {
  const state = {
    powerRange: "24h",
    selectedDeviceId: "",
    alarmFilter: "active",
    deviceTypeFilter: "",
    mode: "screen", // 'screen' | 'pc'
    devicesLoaded: false,
  };

  const STATUS_TEXT = {
    online: "正常",
    warning: "告警",
    fault: "故障",
    offline: "离线",
  };

  function showToast(message) {
    const toast = document.getElementById("toast");
    toast.textContent = message;
    toast.classList.add("show");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => toast.classList.remove("show"), 3200);
  }

  function updateClock() {
    const now = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    const str = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    document.getElementById("live-clock").textContent = str;
  }

  function renderKpi(kpi, pipelineStats) {
    document.getElementById("station-name").textContent = `${kpi.station_name} · 设备实时监控大屏`;
    document.getElementById("kpi-today-energy").textContent = kpi.today_energy_kwh.toLocaleString();
    document.getElementById("kpi-eq-hours").textContent = kpi.equivalent_hours.toFixed(2);
    document.getElementById("kpi-current-power").textContent = kpi.current_power_kw.toLocaleString();
    document.getElementById("kpi-utilization").textContent = kpi.utilization_pct.toFixed(1);
    document.getElementById("kpi-rated").textContent = kpi.rated_power_kw.toLocaleString();
    document.getElementById("kpi-total-energy").textContent = kpi.total_energy_mwh.toFixed(2);
    document.getElementById("kpi-co2").textContent = kpi.co2_reduced_tons.toFixed(2);
    document.getElementById("kpi-online-rate").textContent = kpi.online_rate_pct.toFixed(1);
    document.getElementById("kpi-online-count").textContent = `${kpi.online_devices} / ${kpi.total_devices}`;
    document.getElementById("kpi-pf").textContent = kpi.avg_power_factor.toFixed(3);
    document.getElementById("kpi-freq").textContent = kpi.avg_frequency_hz.toFixed(2);
    document.getElementById("kpi-active-alarms").textContent = kpi.active_alarms;
    document.getElementById("kpi-pass-rate").textContent = pipelineStats.pass_rate_pct.toFixed(1);
    document.getElementById("pipeline-runs-tag").textContent = `累计 ${pipelineStats.total_runs} 批次`;

    const updated = kpi.updated_at ? kpi.updated_at.replace("T", " ").slice(0, 19) : "--";
    document.getElementById("last-updated").textContent = `最新遥测 ${updated}`;
  }

  function renderEnvironment(env) {
    StationCharts.renderIrradianceGauge(env.irradiance_wm2);
    document.getElementById("env-module-temp").textContent = `${env.module_temp_c.toFixed(1)} ℃`;
    document.getElementById("env-ambient-temp").textContent = `${env.ambient_temp_c.toFixed(1)} ℃`;
    document.getElementById("env-wind-speed").textContent = `${env.wind_speed_ms.toFixed(2)} m/s`;
  }

  function renderAlarms(alarmData) {
    const container = document.getElementById("alarm-list");
    if (!alarmData.items.length) {
      container.innerHTML = '<div class="empty-tip">当前筛选条件下无告警记录</div>';
      return;
    }

    container.innerHTML = alarmData.items
      .map((a) => {
        const timeStr = (a.created_at || "").replace("T", " ").slice(5, 19);
        const levelLabel = a.level === "critical" ? "严重" : a.level === "warning" ? "告警" : "提示";
        const actionHtml =
          a.status === "active"
            ? `<button class="btn-ack" data-alarm-id="${a.alarm_id}">确认处理</button>`
            : `<span>已处理 (${a.acknowledged_by || "运维"})</span>`;

        return `
          <div class="alarm-item level-${a.level} status-${a.status}">
            <div class="alarm-top">
              <span class="alarm-dev">${a.device_id} · ${a.device_name || ""}</span>
              <span class="badge badge-${a.level}">${levelLabel}</span>
            </div>
            <div class="alarm-msg">${a.message}</div>
            <div class="alarm-footer">
              <span>${timeStr}</span>
              ${actionHtml}
            </div>
          </div>
        `;
      })
      .join("");
  }

  function renderDeviceTable(devData) {
    const tbody = document.getElementById("device-table-body");
    if (!devData.items.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="empty-tip">暂无匹配设备</td></tr>';
      return;
    }

    tbody.innerHTML = devData.items
      .map((d) => {
        const selectedClass = d.device_id === state.selectedDeviceId ? "selected" : "";
        return `
          <tr data-device-id="${d.device_id}" class="${selectedClass}">
            <td><strong>${d.device_id}</strong></td>
            <td><span class="badge badge-${d.status}">${STATUS_TEXT[d.status] || d.status}</span></td>
            <td>${Number(d.power_kw).toFixed(1)}</td>
            <td>${Number(d.voltage_a).toFixed(1)}</td>
            <td>${Number(d.temperature_c).toFixed(1)}</td>
          </tr>
        `;
      })
      .join("");
  }

  function populateDeviceSelector(allDevices) {
    if (state.devicesLoaded) return;
    const select = document.getElementById("device-selector");
    allDevices
      .filter((d) => d.device_type !== "weather")
      .forEach((d) => {
        const opt = document.createElement("option");
        opt.value = d.device_id;
        opt.textContent = `${d.device_id} (${d.name})`;
        select.appendChild(opt);
      });
    state.devicesLoaded = true;
  }

  async function refreshElectrical() {
    const data = await StationAPI.getElectricalRealtime(state.selectedDeviceId, 24);
    document.getElementById("elec-scope-label").textContent = data.scope;
    StationCharts.renderElectrical(data);
  }

  async function refreshAll() {
    try {
      const [kpi, trend, elec, devices, statusSummary, env, alarms, pipeStats] = await Promise.all([
        StationAPI.getOverviewKpi(),
        StationAPI.getPowerTrend(state.powerRange),
        StationAPI.getElectricalRealtime(state.selectedDeviceId, 24),
        StationAPI.getDevices(state.deviceTypeFilter),
        StationAPI.getDeviceStatusSummary(),
        StationAPI.getEnvironmentMetrics(),
        StationAPI.getAlarms(state.alarmFilter),
        StationAPI.getPipelineStats(),
      ]);

      renderKpi(kpi, pipeStats);
      StationCharts.renderPowerTrend(trend);
      document.getElementById("elec-scope-label").textContent = elec.scope;
      StationCharts.renderElectrical(elec);
      StationCharts.renderDeviceStatus(statusSummary);
      renderEnvironment(env);
      StationCharts.renderPipelineStats(pipeStats);
      renderAlarms(alarms);
      renderDeviceTable(devices);

      if (!state.devicesLoaded) {
        const allDevs = state.deviceTypeFilter ? (await StationAPI.getDevices()).items : devices.items;
        populateDeviceSelector(allDevs);
      }
    } catch (err) {
      console.error("Dashboard refresh failed:", err);
      showToast(`数据刷新异常: ${err.message}`);
    }
  }

  function bindEvents() {
    // 时间维度切换 (24h / 7d)
    document.querySelectorAll(".seg-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        document.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.powerRange = btn.dataset.range;
        const trend = await StationAPI.getPowerTrend(state.powerRange);
        StationCharts.renderPowerTrend(trend);
      });
    });

    // 设备电气曲线切换
    document.getElementById("device-selector").addEventListener("change", async (e) => {
      state.selectedDeviceId = e.target.value;
      await refreshElectrical();
      const devs = await StationAPI.getDevices(state.deviceTypeFilter);
      renderDeviceTable(devs);
    });

    // 点击设备表格行联动电气曲线
    document.getElementById("device-table-body").addEventListener("click", async (e) => {
      const row = e.target.closest("tr[data-device-id]");
      if (!row) return;
      const devId = row.dataset.deviceId;
      if (devId === "MET-01") return;
      state.selectedDeviceId = state.selectedDeviceId === devId ? "" : devId;
      document.getElementById("device-selector").value = state.selectedDeviceId;
      await refreshElectrical();
      const devs = await StationAPI.getDevices(state.deviceTypeFilter);
      renderDeviceTable(devs);
    });

    // 设备类型筛选
    document.getElementById("device-type-filter").addEventListener("change", async (e) => {
      state.deviceTypeFilter = e.target.value;
      const devs = await StationAPI.getDevices(state.deviceTypeFilter);
      renderDeviceTable(devs);
    });

    // 告警状态筛选
    document.getElementById("alarm-filter").addEventListener("change", async (e) => {
      state.alarmFilter = e.target.value;
      const alarms = await StationAPI.getAlarms(state.alarmFilter);
      renderAlarms(alarms);
    });

    // 确认处理告警
    document.getElementById("alarm-list").addEventListener("click", async (e) => {
      const btn = e.target.closest(".btn-ack");
      if (!btn) return;
      const alarmId = Number(btn.dataset.alarmId);
      btn.disabled = true;
      try {
        await StationAPI.ackAlarm(alarmId, "运维值班员");
        showToast(`告警 #${alarmId} 已确认处理`);
        await refreshAll();
      } catch (err) {
        showToast(`确认失败: ${err.message}`);
        btn.disabled = false;
      }
    });

    // 手动触发一批传感器日志采集与清洗
    document.getElementById("btn-ingest").addEventListener("click", async () => {
      const btn = document.getElementById("btn-ingest");
      btn.disabled = true;
      try {
        const res = await StationAPI.triggerIngest("dashboard_manual_sync", 0.18);
        showToast(`采集完成：上报 ${res.total_records} 条，有效入库 ${res.valid_records} 条（通过率 ${res.pass_rate_pct}%）`);
        await refreshAll();
      } catch (err) {
        showToast(`采集失败: ${err.message}`);
      } finally {
        btn.disabled = false;
      }
    });

    // 大屏模式 / PC 运维模式双端切换
    document.getElementById("btn-mode-toggle").addEventListener("click", () => {
      const btn = document.getElementById("btn-mode-toggle");
      if (state.mode === "screen") {
        state.mode = "pc";
        document.body.classList.remove("mode-screen");
        document.body.classList.add("mode-pc");
        btn.textContent = "切换大屏模式";
        showToast("已切换至 PC 运维模式");
      } else {
        state.mode = "screen";
        document.body.classList.remove("mode-pc");
        document.body.classList.add("mode-screen");
        btn.textContent = "切换 PC 模式";
        showToast("已切换至大屏监控模式");
      }
      setTimeout(StationCharts.resizeAll, 120);
    });

    // 全屏切换
    document.getElementById("btn-fullscreen").addEventListener("click", () => {
      if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen?.();
      } else {
        document.exitFullscreen?.();
      }
    });

    window.addEventListener("resize", StationCharts.resizeAll);
  }

  document.addEventListener("DOMContentLoaded", () => {
    updateClock();
    setInterval(updateClock, 1000);
    bindEvents();
    refreshAll();
    // 每 15 秒自动轮询刷新多端数据
    setInterval(refreshAll, 15000);
  });
})();
