/* ==========================================================================
   Catalog App — Detail Page
   Action copy, status badge toggles, comment interactions.
   ========================================================================== */

import { initCopyButtons } from "../components/copy.js";

export function initDetailPage() {
    // Price / ID copy buttons
    initCopyButtons();

    // Status badge press effect
    document.querySelectorAll(".cat-status-badge").forEach((badge) => {
        badge.addEventListener("click", () => {
            badge.classList.add("scale-95");
            setTimeout(() => badge.classList.remove("scale-95"), 150);
        });
    });
}
