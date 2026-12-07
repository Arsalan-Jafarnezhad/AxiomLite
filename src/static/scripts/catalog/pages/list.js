/* ==========================================================================
   Catalog App — List Page
   Search/filter debounce, row action confirmations, empty-state handling.
   ========================================================================== */

export function initListPage() {
    // Debounced search input
    const search = document.getElementById("cat-search");
    if (search) {
        let timer;
        search.addEventListener("input", () => {
            clearTimeout(timer);
            timer = setTimeout(() => {
                const form = search.closest("form");
                if (form) form.requestSubmit?.();
            }, 300);
        });
    }

    // Delete confirmation via data attribute
    document.querySelectorAll("[data-cat-confirm]").forEach((btn) => {
        btn.addEventListener("click", (e) => {
            const msg = btn.getAttribute("data-cat-confirm") || "Are you sure?";
            if (!confirm(msg)) e.preventDefault();
        });
    });

    // Table row click navigation
    document.querySelectorAll("[data-cat-row-link]").forEach((row) => {
        row.addEventListener("click", (e) => {
            if (e.target.tagName === "A" || e.target.closest("a, button")) return;
            const url = row.getAttribute("data-cat-row-link");
            if (url) window.location.href = url;
        });
    });
}
