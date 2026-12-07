/* ==========================================================================
   Catalog App — Main Entry Point
   Initializes all catalog UI components and page scripts.
   ========================================================================== */

import { initDropdowns } from "./components/dropdown.js";
import { initDataTables } from "./components/data-table.js";
import { initModals } from "./components/modal.js";
import { initCopyButtons } from "./components/copy.js";

document.addEventListener("DOMContentLoaded", () => {
    initDropdowns();
    initDataTables();
    initModals();
    initCopyButtons();

    const page = document.body.dataset.catPage;
    if (page === "list") {
        import("./pages/list.js").then(({ initListPage }) => initListPage());
    } else if (page === "detail") {
        import("./pages/detail.js").then(({ initDetailPage }) => initDetailPage());
    } else if (page === "form") {
        import("./pages/form.js").then(({ initFormPage }) => initFormPage());
    }
});
