const rows = new Map(Array.from(document.querySelectorAll("[data-job]"), row => [row.dataset.job, row]));
const statusLine = document.querySelector("#worker-state");
let active = statusLine.textContent.startsWith("A batch");

window.setInterval(async () => {
  try {
    const response = await fetch("/queue/status");
    if (!response.ok) return;
    const info = await response.json();
    if (active && !info.active) {
      window.location.reload();
      return;
    }
    active = Boolean(info.active);
    statusLine.textContent = active ? "A batch is running." : "Worker is idle.";
    for (const job of info.rows) {
      const row = rows.get(job.id);
      if (!row) continue;
      if (job.title) row.querySelector(".queue-name").textContent = job.title;
      row.querySelector(".stage").textContent = job.stage;
      row.querySelector(".state").textContent = job.status;
      row.querySelector(".queue-error").textContent = job.error || "";
    }
  } catch {
    statusLine.textContent = "Waiting for the local worker.";
  }
}, 2500);
