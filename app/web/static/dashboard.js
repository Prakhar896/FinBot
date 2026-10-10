const SERIES_VARS = ["--series-1", "--series-2", "--series-3", "--series-4", "--series-5", "--series-6", "--series-7", "--series-8"];

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function colorForIndex(index) {
  if (index < SERIES_VARS.length) return cssVar(SERIES_VARS[index]);
  return cssVar("--series-other");
}

function utcIsoToLocalParts(isoUtc, tz) {
  const date = new Date(isoUtc);
  const fmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: tz,
    year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hour12: false,
  });
  const parts = Object.fromEntries(fmt.formatToParts(date).map((p) => [p.type, p.value]));
  return { date: `${parts.year}-${parts.month}-${parts.day}`, time: `${parts.hour}:${parts.minute}` };
}

function authHeaders() {
  const token = localStorage.getItem("finbot_token");
  return token ? { Authorization: "Bearer " + token } : {};
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...authHeaders(), ...(options.headers || {}) },
  });
  if (res.status === 401) {
    localStorage.removeItem("finbot_token");
    window.location.href = "/";
    throw new Error("Session expired.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${res.status})`);
  }
  if (res.status === 204) return null;
  return res.json();
}

document.body.addEventListener("htmx:configRequest", (e) => {
  const token = localStorage.getItem("finbot_token");
  if (token) e.detail.headers["Authorization"] = "Bearer " + token;
});

document.body.addEventListener("htmx:responseError", (e) => {
  if (e.detail.xhr.status === 401) {
    localStorage.removeItem("finbot_token");
    window.location.href = "/";
    return;
  }
  try {
    const body = JSON.parse(e.detail.xhr.responseText);
    alert(body.detail || "Something went wrong.");
  } catch {
    alert("Something went wrong.");
  }
});

// Chart.js instances deliberately live outside Alpine's reactive x-data object.
// Alpine proxies every property of the returned component object, and a Chart.js
// instance (canvas refs, internal WeakMaps, getters) does not survive being
// wrapped in a reactive Proxy — it silently fails to render with no visible error.
const chartInstances = {};

function dashboard() {
  return {
    tab: "overview",
    profile: { currency: "", timezone: "" },
    summary: { today: {}, week: {}, month: {} },
    editing: null,
    editModalOpen: false,

    async init() {
      try {
        this.profile = await api("/api/me");
      } catch (e) {
        return;
      }
      await this.refreshStats();
      document.body.addEventListener("stats-changed", () => this.refreshStats());
    },

    async refreshStats() {
      const [today, week, month] = await Promise.all([
        api("/api/stats/summary?period=today"),
        api("/api/stats/summary?period=week"),
        api("/api/stats/summary?period=month"),
      ]);
      this.summary = { today: today.totals, week: week.totals, month: month.totals };
      await this.renderTimeseriesChart();
      await this.renderCategoryChart();
    },

    formatTotals(totals) {
      const entries = Object.entries(totals || {});
      if (entries.length === 0) return "—";
      return entries.map(([cur, amt]) => `${amt.toFixed(2)} ${cur}`).join(", ");
    },

    async renderTimeseriesChart() {
      const data = await api("/api/stats/timeseries?granularity=day&buckets=30");
      const currencies = [...new Set(data.flatMap((d) => Object.keys(d.totals)))].sort();
      const datasets = currencies.map((cur, i) => ({
        label: cur,
        data: data.map((d) => d.totals[cur] ?? null),
        borderColor: colorForIndex(i),
        backgroundColor: colorForIndex(i),
        borderWidth: 2,
        pointRadius: 3,
        pointHoverRadius: 5,
        tension: 0,
        spanGaps: true,
      }));
      this.renderChart("timeseries", "line", {
        labels: data.map((d) => d.period),
        datasets,
      });
    },

    async renderCategoryChart() {
      const data = await api("/api/stats/by-category");
      const currencies = [...new Set(data.flatMap((d) => Object.keys(d.totals)))].sort();
      const datasets = currencies.map((cur, i) => ({
        label: cur,
        data: data.map((d) => d.totals[cur] ?? 0),
        backgroundColor: colorForIndex(i),
        borderRadius: 4,
        maxBarThickness: 28,
      }));
      this.renderChart("category", "bar", {
        labels: data.map((d) => d.category),
        datasets,
      });
    },

    renderChart(key, type, data) {
      const canvas = document.getElementById(`chart-${key}`);
      if (!canvas) return;
      if (chartInstances[key]) chartInstances[key].destroy();
      chartInstances[key] = new Chart(canvas, {
        type,
        data,
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            x: { grid: { color: cssVar("--gridline") }, ticks: { color: cssVar("--text-muted") } },
            y: { grid: { color: cssVar("--gridline") }, ticks: { color: cssVar("--text-muted") }, beginAtZero: true },
          },
          plugins: {
            legend: { display: data.datasets.length > 1, labels: { color: cssVar("--text-secondary") } },
          },
        },
      });
    },

    openEdit(expense) {
      const { date, time } = utcIsoToLocalParts(expense.datetime_utc, this.profile.timezone);
      this.editing = {
        id: expense.id,
        amount: expense.amount,
        category: expense.category,
        location: expense.location || "",
        currency: expense.currency,
        date,
        time,
      };
      this.editModalOpen = true;
    },

    closeEdit() {
      this.editModalOpen = false;
      this.editing = null;
    },

    async submitEdit() {
      const form = new FormData();
      form.set("amount", this.editing.amount);
      form.set("category", this.editing.category);
      form.set("location", this.editing.location);
      form.set("currency", this.editing.currency);
      form.set("date", this.editing.date);
      form.set("time", this.editing.time);
      const res = await fetch(`/partials/expenses/${this.editing.id}`, {
        method: "PATCH",
        headers: authHeaders(),
        body: form,
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        alert(body.detail || "Could not update expense.");
        return;
      }
      this.closeEdit();
      document.body.dispatchEvent(new Event("expenses-changed"));
      document.body.dispatchEvent(new Event("stats-changed"));
    },

    async saveProfile() {
      try {
        this.profile = await api("/api/me", {
          method: "PATCH",
          body: JSON.stringify({ currency: this.profile.currency, timezone: this.profile.timezone }),
        });
        alert("Profile updated.");
      } catch (e) {
        alert(e.message);
      }
    },

    async logout() {
      try {
        await api("/api/auth/logout", { method: "POST" });
      } finally {
        localStorage.removeItem("finbot_token");
        window.location.href = "/";
      }
    },

    drilldown: { granularity: "month", date: new Date().toISOString().slice(0, 7) },

    async bulkRecategorize() {
      const category = prompt("Recategorize all expenses in this period to:");
      if (!category) return;
      try {
        const result = await api(`/api/expenses/period/${this.drilldown.granularity}/${this.drilldown.date}`, {
          method: "PATCH",
          body: JSON.stringify({ category }),
        });
        alert(`Updated ${result.affected} expense(s).`);
        document.body.dispatchEvent(new Event("expenses-changed"));
        document.body.dispatchEvent(new Event("stats-changed"));
      } catch (e) {
        alert(e.message);
      }
    },

    async bulkDelete() {
      if (!confirm(`Delete ALL expenses in this period (${this.drilldown.granularity} ${this.drilldown.date})?`)) return;
      try {
        const result = await api(`/api/expenses/period/${this.drilldown.granularity}/${this.drilldown.date}`, {
          method: "DELETE",
        });
        alert(`Deleted ${result.affected} expense(s).`);
        document.body.dispatchEvent(new Event("expenses-changed"));
        document.body.dispatchEvent(new Event("stats-changed"));
      } catch (e) {
        alert(e.message);
      }
    },
  };
}
