(() => {
    "use strict";

    const STORAGE_KEY = "careerai-theme";
    const readTheme = () => {
        try {
            const saved = localStorage.getItem(STORAGE_KEY);
            return saved === "dark" || saved === "light" ? saved : "light";
        } catch (_) {
            return "light";
        }
    };

    const applyTheme = (theme) => {
        const selected = theme === "dark" ? "dark" : "light";
        document.documentElement.setAttribute("data-theme", selected);
        const button = document.getElementById("themeToggle");
        if (button) {
            const dark = selected === "dark";
            button.textContent = dark ? "☀️ Light mode" : "🌙 Dark mode";
            button.setAttribute("aria-pressed", String(dark));
            button.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
            button.title = dark ? "Switch to light mode" : "Switch to dark mode";
        }
    };

    applyTheme(readTheme());

    document.addEventListener("DOMContentLoaded", () => {
        applyTheme(readTheme());
        const button = document.getElementById("themeToggle");
        if (!button) return;
        button.addEventListener("click", () => {
            const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
            try {
                localStorage.setItem(STORAGE_KEY, next);
            } catch (_) {
                // Theme still changes for the current page if storage is unavailable.
            }
            applyTheme(next);
        });
    });
})();
