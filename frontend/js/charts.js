/**
 * ECharts 5 visualization manager for the New Energy Station Dashboard.
 */
const StationCharts = (() => {
  const instances = {};

  function getChart(id) {
    const el = document.getElementById(id);
    if (!el || !window.echarts) return null;
    if (!instances[id]) {
      instances[id] = echarts.init(el);
    }
    return instances[id];
  }

  function resizeAll() {
    Object.values(instances).forEach((chart) => {
      if (chart && !chart.isDisposed()) chart.resize();
    });
  }

  const axisStyle = {
    axisLine: { lineStyle: { color: "rgba(138, 164, 194, 0.35)" } },
    axisLabel: { color: "#8aa4c2", fontSize: 11 },
    splitLine: { lineStyle: { color: "rgba(56, 189, 248, 0.1)", type: "dashed" } },
  };

  function renderPowerTrend(data) {
    const chart = getChart("chart-power-trend");
    if (!chart) return;

    const labels = data.points.map((p) => p.label);
    const powerVals = data.points.map((p) => p.total_power_kw);
    const energyVals = data.points.map((p) => p.total_energy_kwh);

    chart.setOption({
      tooltip: {
        trigger: "axis",
        backgroundColor: "rgba(10, 24, 44, 0.94)",
        borderColor: "rgba(0, 229, 255, 0.4)",
        textStyle: { color: "#e8f1fb", fontSize: 12 },
      },
      legend: {
        top: 0,
        left: "center",
        textStyle: { color: "#cbd5e1", fontSize: 11 },
      },
      grid: { left: 48, right: 54, top: 38, bottom: 26 },
      xAxis: { type: "category", data: labels, ...axisStyle },
      yAxis: [
        { type: "value", name: "功率(kW)", nameTextStyle: { color: "#8aa4c2", fontSize: 11 }, ...axisStyle },
        { type: "value", name: "发电量(kWh)", nameTextStyle: { color: "#8aa4c2", fontSize: 11 }, ...axisStyle, splitLine: { show: false } },
      ],
      series: [
        {
          name: "发电量 (kWh)",
          type: "bar",
          yAxisIndex: 1,
          barMaxWidth: 16,
          itemStyle: {
            borderRadius: [4, 4, 0, 0],
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: "rgba(16, 185, 129, 0.85)" },
              { offset: 1, color: "rgba(16, 185, 129, 0.15)" },
            ]),
          },
          data: energyVals,
        },
        {
          name: "实时功率 (kW)",
          type: "line",
          smooth: true,
          symbol: "circle",
          symbolSize: 5,
          lineStyle: { width: 2.5, color: "#00e5ff" },
          itemStyle: { color: "#00e5ff" },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: "rgba(0, 229, 255, 0.28)" },
              { offset: 1, color: "rgba(0, 229, 255, 0.02)" },
            ]),
          },
          data: powerVals,
        },
      ],
    });
  }

  function renderElectrical(data) {
    const vChart = getChart("chart-voltage");
    const cChart = getChart("chart-current");
    if (!vChart || !cChart) return;

    const labels = data.points.map((p) => p.label);

    vChart.setOption({
      title: { text: "三相电压 (V)", left: 6, top: 0, textStyle: { color: "#94b8db", fontSize: 12, fontWeight: 500 } },
      tooltip: {
        trigger: "axis",
        backgroundColor: "rgba(10, 24, 44, 0.94)",
        borderColor: "rgba(0, 229, 255, 0.4)",
        textStyle: { color: "#e8f1fb", fontSize: 12 },
      },
      legend: { right: 8, top: 0, textStyle: { color: "#cbd5e1", fontSize: 11 } },
      grid: { left: 46, right: 16, top: 30, bottom: 24 },
      xAxis: { type: "category", data: labels, ...axisStyle },
      yAxis: { type: "value", min: 340, max: 430, ...axisStyle },
      series: [
        { name: "A相电压", type: "line", smooth: true, showSymbol: false, lineStyle: { width: 2, color: "#38bdf8" }, data: data.points.map((p) => p.voltage_a) },
        { name: "B相电压", type: "line", smooth: true, showSymbol: false, lineStyle: { width: 2, color: "#34d399" }, data: data.points.map((p) => p.voltage_b) },
        { name: "C相电压", type: "line", smooth: true, showSymbol: false, lineStyle: { width: 2, color: "#fbbf24" }, data: data.points.map((p) => p.voltage_c) },
      ],
    });

    cChart.setOption({
      title: { text: "三相电流 (A)", left: 6, top: 0, textStyle: { color: "#94b8db", fontSize: 12, fontWeight: 500 } },
      tooltip: {
        trigger: "axis",
        backgroundColor: "rgba(10, 24, 44, 0.94)",
        borderColor: "rgba(0, 229, 255, 0.4)",
        textStyle: { color: "#e8f1fb", fontSize: 12 },
      },
      legend: { right: 8, top: 0, textStyle: { color: "#cbd5e1", fontSize: 11 } },
      grid: { left: 46, right: 16, top: 30, bottom: 24 },
      xAxis: { type: "category", data: labels, ...axisStyle },
      yAxis: { type: "value", ...axisStyle },
      series: [
        { name: "A相电流", type: "line", smooth: true, showSymbol: false, lineStyle: { width: 2, color: "#818cf8" }, areaStyle: { color: "rgba(129, 140, 248, 0.12)" }, data: data.points.map((p) => p.current_a) },
        { name: "B相电流", type: "line", smooth: true, showSymbol: false, lineStyle: { width: 2, color: "#2dd4bf" }, data: data.points.map((p) => p.current_b) },
        { name: "C相电流", type: "line", smooth: true, showSymbol: false, lineStyle: { width: 2, color: "#f472b6" }, data: data.points.map((p) => p.current_c) },
      ],
    });
  }

  function renderDeviceStatus(summary) {
    const chart = getChart("chart-device-status");
    if (!chart) return;

    const s = summary.by_status;
    chart.setOption({
      tooltip: {
        trigger: "item",
        backgroundColor: "rgba(10, 24, 44, 0.94)",
        borderColor: "rgba(0, 229, 255, 0.4)",
        textStyle: { color: "#e8f1fb", fontSize: 12 },
      },
      legend: {
        orient: "vertical",
        right: 6,
        top: "middle",
        textStyle: { color: "#cbd5e1", fontSize: 12 },
      },
      series: [
        {
          name: "设备状态",
          type: "pie",
          radius: ["48%", "74%"],
          center: ["36%", "50%"],
          label: { show: false },
          data: [
            { value: s.online || 0, name: "正常运行", itemStyle: { color: "#10b981" } },
            { value: s.warning || 0, name: "告警运行", itemStyle: { color: "#f59e0b" } },
            { value: s.fault || 0, name: "故障待检", itemStyle: { color: "#ef4444" } },
            { value: s.offline || 0, name: "通信离线", itemStyle: { color: "#64748b" } },
          ],
        },
      ],
    });
  }

  function renderIrradianceGauge(irradiance) {
    const chart = getChart("chart-irradiance");
    if (!chart) return;

    chart.setOption({
      series: [
        {
          type: "gauge",
          min: 0,
          max: 1200,
          radius: "92%",
          center: ["50%", "58%"],
          startAngle: 200,
          endAngle: -20,
          progress: { show: true, width: 10, itemStyle: { color: "#00e5ff" } },
          axisLine: { lineStyle: { width: 10, color: [[1, "rgba(56, 189, 248, 0.18)"]] } },
          axisTick: { show: false },
          splitLine: { length: 6, lineStyle: { color: "#64748b" } },
          axisLabel: { distance: 12, color: "#8aa4c2", fontSize: 9 },
          pointer: { length: "56%", width: 4, itemStyle: { color: "#38bdf8" } },
          title: { offsetCenter: [0, "34%"], color: "#8aa4c2", fontSize: 11 },
          detail: {
            valueAnimation: true,
            offsetCenter: [0, "12%"],
            fontSize: 18,
            fontWeight: 700,
            color: "#ffffff",
            formatter: "{value}",
          },
          data: [{ value: Math.round(irradiance), name: "辐照度 (W/m²)" }],
        },
      ],
    });
  }

  function renderPipelineStats(stats) {
    const chart = getChart("chart-pipeline");
    if (!chart) return;

    const d = stats.dropped_breakdown;
    chart.setOption({
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: "rgba(10, 24, 44, 0.94)",
        borderColor: "rgba(0, 229, 255, 0.4)",
        textStyle: { color: "#e8f1fb", fontSize: 12 },
      },
      grid: { left: 74, right: 32, top: 12, bottom: 20 },
      xAxis: { type: "value", ...axisStyle },
      yAxis: {
        type: "category",
        data: ["格式非法", "重复帧", "缺必填字段", "超量程异常", "有效入库"],
        ...axisStyle,
        splitLine: { show: false },
      },
      series: [
        {
          type: "bar",
          barMaxWidth: 14,
          label: { show: true, position: "right", color: "#cbd5e1", fontSize: 11 },
          data: [
            { value: d.invalid_format, itemStyle: { color: "#94a3b8", borderRadius: [0, 4, 4, 0] } },
            { value: d.duplicate, itemStyle: { color: "#818cf8", borderRadius: [0, 4, 4, 0] } },
            { value: d.missing_field, itemStyle: { color: "#f59e0b", borderRadius: [0, 4, 4, 0] } },
            { value: d.out_of_range, itemStyle: { color: "#ef4444", borderRadius: [0, 4, 4, 0] } },
            { value: stats.valid_records, itemStyle: { color: "#10b981", borderRadius: [0, 4, 4, 0] } },
          ],
        },
      ],
    });
  }

  return {
    resizeAll,
    renderPowerTrend,
    renderElectrical,
    renderDeviceStatus,
    renderIrradianceGauge,
    renderPipelineStats,
  };
})();
