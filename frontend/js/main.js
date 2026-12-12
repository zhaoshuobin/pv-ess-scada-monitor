/**
 * Main controller for the Industrial SCADA New Energy Station Monitoring Platform.
 */
(() => {
  const state = {
    stationId: "",
    powerRange: "24h",
    selectedDeviceId: "",
    alarmFilter: "active",
    deviceTypeFilter: "",
    sampleFilter: "",
    mode: "screen",
    stationsLoaded: false,
    pendingAckAlarmId: null,
    drawerDeviceId: null,
  };

  const STATUS_TEXT = { online: "正常", warning: "告警", fault: "故障", offline: "离线" };
  const ESS_STATE_TEXT = { charging: "谷电充电", discharging: "削峰放电", standby: "热备待机" };
  const DROP_REASON_TEXT = {
    missing_field: "缺必填字段",
    out_of_range: "物理超量程异常",
    duplicate: "重复上报帧",
    invalid_format: "协议格式非法",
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
    document.getElementById("live-clock").textContent =
      `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
  }

  function renderKpi(kpi, pipelineStats) {
    document.getElementById("station-name").textContent = kpi.station_name;
    const updated = kpi.updated_at ? kpi.updated_at.replace("T", " ").slice(0, 19) : "--";
    document.getElementById("gateway-subtitle").textContent =
      `协议链路：${kpi.gateway_protocol} · 网关 ${kpi.gateway_host} · 最新遥测 ${updated}`;
    document.getElementById("hdr-latency").textContent = `${kpi.gateway_latency_ms}ms`;

    document.getElementById("kpi-today-energy").textContent = kpi.today_energy_kwh.toLocaleString();
    document.getElementById("kpi-eq-hours").textContent = kpi.equivalent_hours.toFixed(2);
    document.getElementById("kpi-current-power").textContent = kpi.current_power_kw.toLocaleString();
    document.getElementById("kpi-conv-eff").textContent = kpi.avg_conversion_eff_pct.toFixed(2);
    document.getElementById("kpi-utilization").textContent = kpi.utilization_pct.toFixed(1);
    document.getElementById("kpi-pr").textContent = kpi.pr_pct.toFixed(1);
    document.getElementById("kpi-total-energy").textContent = kpi.total_energy_mwh.toFixed(2);
    document.getElementById("kpi-co2").textContent = kpi.co2_reduced_tons.toFixed(1);

    document.getElementById("kpi-ess-soc").textContent = kpi.ess_avg_soc_pct.toFixed(1);
    document.getElementById("kpi-ess-power").textContent = kpi.ess_power_kw.toFixed(1);
    const essBadge = document.getElementById("kpi-ess-badge");
    essBadge.textContent = ESS_STATE_TEXT[kpi.ess_charge_state] || kpi.ess_charge_state;
    essBadge.className = `badge ess-tag badge-${kpi.ess_charge_state}`;

    document.getElementById("kpi-online-rate").textContent = kpi.online_rate_pct.toFixed(1);
    document.getElementById("kpi-online-count").textContent = `${kpi.online_devices}/${kpi.total_devices}`;
    document.getElementById("kpi-pf").textContent = kpi.avg_power_factor.toFixed(3);
    document.getElementById("kpi-freq").textContent = kpi.avg_frequency_hz.toFixed(2);
    document.getElementById("kpi-active-alarms").textContent = kpi.active_alarms;
    document.getElementById("kpi-pass-rate").textContent = pipelineStats.pass_rate_pct.toFixed(1);
    document.getElementById("pipeline-runs-tag").textContent = `累计 ${pipelineStats.total_runs} 批次`;
    document.getElementById("dev-total-tag").textContent = `${kpi.total_devices} 台受控终端`;
  }

  function renderEnvironment(env) {
    StationCharts.renderIrradianceGauge(env.irradiance_wm2);
    document.getElementById("env-dev-tag").textContent = `${env.device_id || "MET"} 气象站`;
    document.getElementById("env-module-temp").textContent = `${env.module_temp_c.toFixed(1)} ℃`;
    document.getElementById("env-ambient-temp").textContent = `${env.ambient_temp_c.toFixed(1)} ℃`;
    document.getElementById("env-wind-speed").textContent = `${env.wind_speed_ms.toFixed(2)} m/s`;
  }

  function renderAlarms(alarmData) {
    const container = document.getElementById("alarm-list");
    if (!alarmData.items.length) {
      container.innerHTML = '<div class="empty-tip">当前筛选条件下无告警工单</div>';
      return;
    }

    container.innerHTML = alarmData.items
      .map((a) => {
        const timeStr = (a.created_at || "").replace("T", " ").slice(5, 19);
        const levelLabel = a.level === "critical" ? "严重" : a.level === "warning" ? "告警" : "提示";
        const noteHtml = a.resolution_note ? `<div class="alarm-note">消缺备注：${a.resolution_note}</div>` : "";
        const actionHtml =
          a.status === "active"
            ? `<button class="btn-ack" data-alarm-id="${a.alarm_id}" data-alarm-desc="${a.alarm_code} · ${a.device_id} · ${a.message}">消缺确认</button>`
            : `<span>已消缺 · ${a.acknowledged_by || "运维"}</span>`;

        return `
          <div class="alarm-item level-${a.level} status-${a.status}">
            <div class="alarm-top">
              <div>
                <span class="alarm-code">${a.alarm_code}</span>
                <span class="alarm-dev">${a.device_id}</span>
              </div>
              <span class="badge badge-${a.level}">${levelLabel}</span>
            </div>
            <div class="alarm-msg">${a.message}</div>
            ${noteHtml}
            <div class="alarm-footer">
              <span>${a.zone || ""} · ${timeStr}</span>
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
        const dcOrSoc =
          d.device_type === "storage"
            ? `SOC ${d.soc_pct != null ? d.soc_pct.toFixed(0) : "--"}%`
            : d.device_type === "weather"
              ? "24V"
              : `${Number(d.dc_voltage_v).toFixed(0)}V`;
        return `
          <tr data-device-id="${d.device_id}" class="${selectedClass}">
            <td><strong>${d.device_id}</strong></td>
            <td><span class="badge badge-${d.status}">${STATUS_TEXT[d.status] || d.status}</span></td>
            <td>${Number(d.power_kw).toFixed(1)}</td>
            <td>${dcOrSoc}</td>
            <td>${Number(d.temperature_c).toFixed(1)}</td>
          </tr>
        `;
      })
      .join("");
  }

  function populateDeviceSelector(devices) {
    const select = document.getElementById("device-selector");
    const prev = state.selectedDeviceId;
    select.innerHTML = '<option value="">全站并网母线</option>';
    devices
      .filter((d) => d.device_type !== "weather")
      .forEach((d) => {
        const opt = document.createElement("option");
        opt.value = d.device_id;
        opt.textContent = `${d.device_id} · ${d.name}`;
        select.appendChild(opt);
      });
    select.value = devices.some((d) => d.device_id === prev) ? prev : "";
    state.selectedDeviceId = select.value;
  }

  async function loadStations() {
    if (state.stationsLoaded) return;
    const data = await StationAPI.getStations();
    const sel = document.getElementById("station-selector");
    data.items.forEach((s) => {
      const opt = document.createElement("option");
      opt.value = s.station_id;
      opt.textContent = `${s.name} (${s.online_count}/${s.device_count})`;
      sel.appendChild(opt);
    });
    state.stationsLoaded = true;
  }

  async function openDeviceDrawer(deviceId) {
    try {
      const data = await StationAPI.getDeviceDetail(deviceId);
      const dev = data.device;
      const latest = data.latest || {};
      state.drawerDeviceId = deviceId;

      document.getElementById("drawer-dev-title").textContent = `${dev.device_id} · ${dev.name}`;
      document.getElementById("drawer-dev-sub").textContent = `${dev.manufacturer} ${dev.model} · SN: ${dev.serial_no}`;

      const metaItems = [
        ["所属方阵", dev.zone],
        ["采集协议与网关", `${dev.protocol} (${dev.gateway_ip})`],
        ["通信延迟 / 状态", `${dev.comm_latency_ms} ms · ${STATUS_TEXT[dev.status] || dev.status}`],
        ["额定装机容量", `${dev.rated_power_kw} kW`],
        ["实时有功功率", `${Number(latest.power_kw || 0).toFixed(2)} kW`],
        ["并网 A 相电压", `${Number(latest.voltage_a || 0).toFixed(1)} V`],
        dev.device_type === "storage"
          ? ["电池 SOC / 状态", `${latest.soc_pct ?? "--"}% (${ESS_STATE_TEXT[latest.charge_state] || "--"})`]
          : ["直流侧电压 / 效率", `${Number(latest.dc_voltage_v || 0).toFixed(1)} V · ${Number(latest.conversion_eff_pct || 0).toFixed(2)}%`],
        ["设备模块温度", `${Number(latest.temperature_c || 0).toFixed(1)} ℃`],
      ];

      document.getElementById("drawer-meta-grid").innerHTML = metaItems
        .map(([k, v]) => `<div class="meta-box"><span>${k}</span><strong>${v}</strong></div>`)
        .join("");

      const mpptSection = document.getElementById("drawer-mppt-section");
      if (data.mppt_diagnosis && data.mppt_diagnosis.strings) {
        mpptSection.classList.remove("hidden");
        const diag = data.mppt_diagnosis;
        document.getElementById("drawer-mppt-dispersion").textContent = `支路离散率 ${diag.dispersion_pct}%`;
        document.getElementById("drawer-mppt-note").textContent =
          `采样时段：${diag.sample_ts.replace("T", " ").slice(0, 16)} · 直流电压 ${diag.dc_voltage_v}V · 转换效率 ${diag.conversion_eff_pct}%`;
        StationCharts.renderMpptStrings(diag.strings);
      } else {
        mpptSection.classList.add("hidden");
      }

      document.getElementById("btn-focus-device-chart").style.display = dev.device_type === "weather" ? "none" : "inline-block";
      document.getElementById("device-drawer-backdrop").classList.remove("hidden");
    } catch (err) {
      showToast(`加载设备档案失败: ${err.message}`);
    }
  }

  async function loadGatewaySamples() {
    const container = document.getElementById("sample-list");
    try {
      const data = await StationAPI.getPipelineSamples(state.sampleFilter, 16);
      if (!data.items.length) {
        container.innerHTML = '<div class="empty-tip">暂无抽检报文记录</div>';
        return;
      }
      container.innerHTML = data.items
        .map((s) => {
          const isDropped = s.status === "dropped";
          const badge = isDropped
            ? `<span class="badge badge-dropped">已拦截：${DROP_REASON_TEXT[s.drop_reason] || s.drop_reason}</span>`
            : `<span class="badge badge-online">已规范入库</span>`;
          const cleanedBlock = s.cleaned_payload
            ? `<div class="sample-pre"><strong>[清洗标准化输出]</strong> ${JSON.stringify({
                device_id: s.cleaned_payload.device_id,
                ts: s.cleaned_payload.ts,
                power_kw: s.cleaned_payload.power_kw,
                voltage_a: s.cleaned_payload.voltage_a,
                dc_voltage_v: s.cleaned_payload.dc_voltage_v,
              })}</div>`
            : "";
          return `
            <div class="sample-card ${isDropped ? "dropped" : ""}">
              <div class="sample-head">
                <span><strong>${s.device_id || "未知终端"}</strong> · ${s.protocol} · ${s.gateway_ip}</span>
                ${badge}
              </div>
              <div class="sample-pre"><strong>[原始硬件帧]</strong> ${JSON.stringify(s.raw_payload)}</div>
              ${cleanedBlock}
            </div>
          `;
        })
        .join("");
    } catch (err) {
      container.innerHTML = `<div class="empty-tip">加载失败: ${err.message}</div>`;
    }
  }

  async function refreshElectrical() {
    const data = await StationAPI.getElectricalRealtime(state.selectedDeviceId, state.stationId, 24);
    document.getElementById("elec-scope-label").textContent = data.scope;
    StationCharts.renderElectrical(data);
  }

  async function refreshAll() {
    try {
      await loadStations();
      const [kpi, trend, elec, devices, statusSummary, env, alarms, pipeStats] = await Promise.all([
        StationAPI.getOverviewKpi(state.stationId),
        StationAPI.getPowerTrend(state.powerRange, state.stationId),
        StationAPI.getElectricalRealtime(state.selectedDeviceId, state.stationId, 24),
        StationAPI.getDevices(state.stationId, state.deviceTypeFilter),
        StationAPI.getDeviceStatusSummary(state.stationId),
        StationAPI.getEnvironmentMetrics(state.stationId),
        StationAPI.getAlarms(state.stationId, state.alarmFilter),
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

      const allStationDevs = state.deviceTypeFilter ? (await StationAPI.getDevices(state.stationId)).items : devices.items;
      populateDeviceSelector(allStationDevs);
    } catch (err) {
      console.error("SCADA refresh failed:", err);
      showToast(`数据同步异常: ${err.message}`);
    }
  }

  function bindEvents() {
    // 站场切换
    document.getElementById("station-selector").addEventListener("change", async (e) => {
      state.stationId = e.target.value;
      state.selectedDeviceId = "";
      await refreshAll();
      showToast(state.stationId ? `已切换至站场 ${state.stationId}` : "已切换至全站群集控总览");
    });

    // 24h / 7d 趋势切换
    document.querySelectorAll(".segmented .seg-btn[data-range]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        document.querySelectorAll(".seg-btn[data-range]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.powerRange = btn.dataset.range;
        const trend = await StationAPI.getPowerTrend(state.powerRange, state.stationId);
        StationCharts.renderPowerTrend(trend);
      });
    });

    // 三相电压/电流设备切换
    document.getElementById("device-selector").addEventListener("change", async (e) => {
      state.selectedDeviceId = e.target.value;
      await refreshElectrical();
      const devs = await StationAPI.getDevices(state.stationId, state.deviceTypeFilter);
      renderDeviceTable(devs);
    });

    // 点击设备台账行 -> 打开技术档案与 MPPT 支路诊断抽屉
    document.getElementById("device-table-body").addEventListener("click", (e) => {
      const row = e.target.closest("tr[data-device-id]");
      if (row) openDeviceDrawer(row.dataset.deviceId);
    });

    document.getElementById("btn-close-device-drawer").addEventListener("click", () => {
      document.getElementById("device-drawer-backdrop").classList.add("hidden");
    });
    document.getElementById("device-drawer-backdrop").addEventListener("click", (e) => {
      if (e.target.id === "device-drawer-backdrop") e.target.classList.add("hidden");
    });
    document.getElementById("btn-focus-device-chart").addEventListener("click", async () => {
      if (!state.drawerDeviceId) return;
      state.selectedDeviceId = state.drawerDeviceId;
      document.getElementById("device-selector").value = state.selectedDeviceId;
      document.getElementById("device-drawer-backdrop").classList.add("hidden");
      await refreshElectrical();
      const devs = await StationAPI.getDevices(state.stationId, state.deviceTypeFilter);
      renderDeviceTable(devs);
      showToast(`主图已聚焦至 ${state.selectedDeviceId} 三相曲线`);
    });

    // 网关与原始报文抽检抽屉
    const openGwDrawer = async () => {
      document.getElementById("gateway-drawer-backdrop").classList.remove("hidden");
      await loadGatewaySamples();
    };
    document.getElementById("btn-gateway-drawer").addEventListener("click", openGwDrawer);
    document.getElementById("btn-open-samples").addEventListener("click", openGwDrawer);
    document.getElementById("btn-close-gateway-drawer").addEventListener("click", () => {
      document.getElementById("gateway-drawer-backdrop").classList.add("hidden");
    });
    document.getElementById("gateway-drawer-backdrop").addEventListener("click", (e) => {
      if (e.target.id === "gateway-drawer-backdrop") e.target.classList.add("hidden");
    });

    document.querySelectorAll("#sample-filter-group .seg-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        document.querySelectorAll("#sample-filter-group .seg-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.sampleFilter = btn.dataset.sampleStatus;
        await loadGatewaySamples();
      });
    });

    document.getElementById("btn-replay-frame").addEventListener("click", async () => {
      const btn = document.getElementById("btn-replay-frame");
      btn.disabled = true;
      try {
        const res = await StationAPI.triggerIngest("gateway_frame_replay", 0.18);
        showToast(`网关回放完成：接收 ${res.total_records} 帧，有效入库 ${res.valid_records} 帧（拦截脏数据 ${res.total_records - res.valid_records} 帧）`);
        await Promise.all([loadGatewaySamples(), refreshAll()]);
      } catch (err) {
        showToast(`报文回放失败: ${err.message}`);
      } finally {
        btn.disabled = false;
      }
    });

    // 导出运维日报 CSV
    document.getElementById("btn-export-csv").addEventListener("click", () => {
      const url = StationAPI.getExportUrl(state.stationId);
      const a = document.createElement("a");
      a.href = url;
      a.download = "";
      document.body.appendChild(a);
      a.click();
      a.remove();
      showToast("正在导出运维交接班 CSV 报表...");
    });

    // 设备类型 & 告警状态筛选
    document.getElementById("device-type-filter").addEventListener("change", async (e) => {
      state.deviceTypeFilter = e.target.value;
      const devs = await StationAPI.getDevices(state.stationId, state.deviceTypeFilter);
      renderDeviceTable(devs);
    });
    document.getElementById("alarm-filter").addEventListener("change", async (e) => {
      state.alarmFilter = e.target.value;
      const alarms = await StationAPI.getAlarms(state.stationId, state.alarmFilter);
      renderAlarms(alarms);
    });

    // 告警消缺确认弹窗
    document.getElementById("alarm-list").addEventListener("click", (e) => {
      const btn = e.target.closest(".btn-ack");
      if (!btn) return;
      state.pendingAckAlarmId = Number(btn.dataset.alarmId);
      document.getElementById("ack-modal-desc").textContent = btn.dataset.alarmDesc;
      document.getElementById("ack-note").value = "已派发检修班组现场排查组串遮挡与端子";
      document.getElementById("ack-modal-backdrop").classList.remove("hidden");
    });

    document.querySelectorAll(".chip-btn").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.getElementById("ack-note").value = chip.dataset.note;
      });
    });

    document.getElementById("btn-close-ack-modal").addEventListener("click", () => {
      document.getElementById("ack-modal-backdrop").classList.add("hidden");
    });

    document.getElementById("btn-submit-ack").addEventListener("click", async () => {
      if (!state.pendingAckAlarmId) return;
      const operator = document.getElementById("ack-operator").value.trim() || "运维值班员";
      const note = document.getElementById("ack-note").value.trim() || "已现场核查确认";
      try {
        await StationAPI.ackAlarm(state.pendingAckAlarmId, operator, note);
        document.getElementById("ack-modal-backdrop").classList.add("hidden");
        showToast(`工单 #${state.pendingAckAlarmId} 已消缺归档`);
        await refreshAll();
      } catch (err) {
        showToast(`消缺提交失败: ${err.message}`);
      }
    });

    // 双端模式切换
    document.getElementById("btn-mode-toggle").addEventListener("click", () => {
      const btn = document.getElementById("btn-mode-toggle");
      if (state.mode === "screen") {
        state.mode = "pc";
        document.body.classList.remove("mode-screen");
        document.body.classList.add("mode-pc");
        btn.textContent = "大屏监控模式";
        showToast("已切换至 PC 运维模式");
      } else {
        state.mode = "screen";
        document.body.classList.remove("mode-pc");
        document.body.classList.add("mode-screen");
        btn.textContent = "PC 运维模式";
        showToast("已切换至大屏监控模式");
      }
      setTimeout(StationCharts.resizeAll, 120);
    });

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
    setInterval(refreshAll, 15000);
  });
})();
