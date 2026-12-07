/* ==========================================================================
   Catalog App — Data Table Component
   Row hover, stripe, and copy-on-click for table cells.
   ========================================================================== */

export function initDataTables() {
    document.querySelectorAll(".cat-table").forEach((table) => {
        const rows = table.querySelectorAll("tbody tr");
        rows.forEach((row) => {
            row.addEventListener("mouseenter", () => {
                row.classList.add("bg-base-200/50");
            });
            row.addEventListener("mouseleave", () => {
                row.classList.remove("bg-base-200/50");
            });
        });
    });

    document.querySelectorAll("[data-cat-copy]").forEach((el) => {
        el.addEventListener("click", async () => {
            const text = el.getAttribute("data-cat-copy") || el.innerText;
            try {
                await navigator.clipboard.writeText(text);
                el.classList.add("text-primary");
                const original = el.innerHTML;
                el.innerHTML = "<span class='material-symbols-rounded'>check</span>";
                setTimeout(() => {
                    el.classList.remove("text-primary");
                    el.innerHTML = original;
                }, 1200);
            } catch (err) {
                console.error("Copy failed:", err);
            }
        });
    });
}
