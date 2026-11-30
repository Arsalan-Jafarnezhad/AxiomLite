/* ==========================================================================
   Catalog App — Dropdown Component
   Accessible click-to-toggle dropdown menus.
   ========================================================================== */

export function initDropdowns() {
    document.querySelectorAll("[data-cat-dropdown]").forEach((trigger) => {
        const menuId = trigger.getAttribute("data-cat-dropdown");
        const menu = document.getElementById(menuId);
        if (!menu) return;

        let open = false;

        const close = () => {
            menu.hidden = true;
            open = false;
            trigger.setAttribute("aria-expanded", "false");
        };

        const toggle = () => {
            open = !open;
            menu.hidden = !open;
            trigger.setAttribute("aria-expanded", String(open));
        };

        trigger.addEventListener("click", (e) => {
            e.preventDefault();
            e.stopPropagation();
            toggle();
        });

        document.addEventListener("click", (e) => {
            if (open && !trigger.contains(e.target) && !menu.contains(e.target)) {
                close();
            }
        });

        trigger.addEventListener("keydown", (e) => {
            if (e.key === "Escape") close();
        });
    });
}
