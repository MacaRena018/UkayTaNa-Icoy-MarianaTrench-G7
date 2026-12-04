const revealTargets = document.querySelectorAll(
    ".buyer-hero, .buyer-rack-heading, .buyer-profile-note, " +
    ".inventory-hero, .tabs, " +
    ".seller-hero, .seller-rack-heading, .seller-stat, " +
    ".admin-hero, .admin-metrics > *, .admin-action-card, " +
    ".profile-art, .profile-record, .profile-edit-aside, " +
    ".market-heading, .filter-bar, .listing-card, .empty-state, " +
    ".welcome-panel, .dashboard-grid > *, .stats-grid > *, " +
    ".dashboard-action, .detail-layout, .form-card, .profile-summary, " +
    ".content-card"
);

if ("IntersectionObserver" in window) {
    const revealObserver = new IntersectionObserver((entries, observer) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                entry.target.classList.add("is-visible");
                observer.unobserve(entry.target);
            }
        });
    }, { threshold: 0.12, rootMargin: "0px 0px -28px 0px" });

    revealTargets.forEach((element, index) => {
        element.classList.add("reveal");
        element.style.transitionDelay = `${(index % 5) * 55}ms`;
        revealObserver.observe(element);
    });
} else {
    revealTargets.forEach((element) => element.classList.add("is-visible"));
}

document.documentElement.classList.add("js");

if (window.matchMedia("(pointer: fine)").matches) {
    document.querySelectorAll("[data-tilt]").forEach((element) => {
        element.addEventListener("pointermove", (event) => {
            const bounds = element.getBoundingClientRect();
            const x = (event.clientX - bounds.left) / bounds.width;
            const y = (event.clientY - bounds.top) / bounds.height;
            element.style.setProperty("--tilt-x", `${((0.5 - y) * 7).toFixed(2)}deg`);
            element.style.setProperty("--tilt-y", `${((x - 0.5) * 8).toFixed(2)}deg`);
        });

        element.addEventListener("pointerleave", () => {
            element.style.removeProperty("--tilt-x");
            element.style.removeProperty("--tilt-y");
        });
    });
}
