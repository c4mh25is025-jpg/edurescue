window.EduCharts = (function () {
  function baseOptions(yMax) {
    return {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "#0F2547",
          padding: 10,
          cornerRadius: 8,
        },
      },
      scales: {
        y: {
          beginAtZero: true,
          max: yMax || 100,
          grid: { color: "#F1F5F9" },
          ticks: {
            color: "#64748B",
            callback: function (value) {
              return yMax === 100 ? value + "%" : value;
            },
          },
        },
        x: {
          grid: { display: false },
          ticks: { color: "#64748B" },
        },
      },
    };
  }

  function renderWeeklyLine(canvasId, labels, values) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || typeof Chart === "undefined" || !labels || !labels.length) return;
    new Chart(ctx, {
      type: "line",
      data: {
        labels: labels,
        datasets: [
          {
            label: "Weekly Average (%)",
            data: values,
            borderColor: "#0D9488",
            backgroundColor: "rgba(13, 148, 136, 0.14)",
            borderWidth: 3,
            pointBackgroundColor: "#0F2547",
            pointBorderColor: "#FFFFFF",
            pointBorderWidth: 2,
            pointRadius: 5,
            fill: true,
            tension: 0.35,
          },
        ],
      },
      options: baseOptions(100),
    });
  }

  function renderBar(canvasId, labels, values, colors, horizontal) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || typeof Chart === "undefined" || !labels || !labels.length) return;
    const opts = baseOptions(100);
    if (horizontal) {
      opts.indexAxis = "y";
      opts.scales = {
        x: {
          beginAtZero: true,
          max: 100,
          grid: { color: "#F1F5F9" },
          ticks: {
            color: "#64748B",
            callback: function (v) {
              return v + "%";
            },
          },
        },
        y: {
          grid: { display: false },
          ticks: { color: "#334155" },
        },
      };
    }

    new Chart(ctx, {
      type: "bar",
      data: {
        labels: labels,
        datasets: [
          {
            label: "Average (%)",
            data: values,
            backgroundColor: colors || "#3B82F6",
            borderRadius: 8,
            maxBarThickness: 38,
          },
        ],
      },
      options: opts,
    });
  }

  function renderDoughnut(canvasId, labels, values, colors) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || typeof Chart === "undefined" || !labels || !labels.length) return;
    new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: labels,
        datasets: [
          {
            data: values,
            backgroundColor: colors || ["#0D9488", "#2563EB", "#0F2547"],
            borderWidth: 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "66%",
        plugins: {
          legend: {
            position: "bottom",
            labels: { padding: 16, usePointStyle: true },
          },
        },
      },
    });
  }

  return {
    renderWeeklyLine: renderWeeklyLine,
    renderBar: renderBar,
    renderDoughnut: renderDoughnut,
  };
})();
