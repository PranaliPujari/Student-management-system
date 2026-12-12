document.addEventListener("DOMContentLoaded", function () {
  // Mobile sidebar drawer toggle
  const toggleBtn = document.getElementById("sidebarToggle");
  const closeBtn = document.getElementById("sidebarClose");
  const sidebar = document.getElementById("sisSidebar");
  const backdrop = document.getElementById("sisBackdrop");

  function setSidebarOpen(open) {
    if (!sidebar) return;
    sidebar.classList.toggle("show", open);
    if (backdrop) backdrop.classList.toggle("show", open);
    document.body.classList.toggle("sidebar-open", open);
  }

  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener("click", function () {
      setSidebarOpen(!sidebar.classList.contains("show"));
    });
  }
  if (closeBtn) {
    closeBtn.addEventListener("click", function () {
      setSidebarOpen(false);
    });
  }
  if (backdrop) {
    backdrop.addEventListener("click", function () {
      setSidebarOpen(false);
    });
  }
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      setSidebarOpen(false);
    }
  });
  if (sidebar) {
    sidebar.querySelectorAll("a.nav-link").forEach(function (link) {
      link.addEventListener("click", function () {
        if (window.innerWidth < 992) {
          setSidebarOpen(false);
        }
      });
    });
  }

  // Quick bulk attendance selector
  document.querySelectorAll("[data-mark-all]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const targetStatus = btn.getAttribute("data-mark-all");
      document.querySelectorAll("input.att-radio[value='" + targetStatus + "']").forEach(function (radio) {
        radio.checked = true;
      });
    });
  });

  // Demo credential quick-fill buttons on login page
  document.querySelectorAll("[data-demo-user]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const userField = document.getElementById("username");
      const passField = document.getElementById("password");
      if (userField && passField) {
        userField.value = btn.getAttribute("data-demo-user");
        passField.value = btn.getAttribute("data-demo-pass");
      }
    });
  });

  // Bootstrap client-side validation
  document.querySelectorAll("form.needs-validation").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!form.checkValidity()) {
        event.preventDefault();
        event.stopPropagation();
      }
      form.classList.add("was-validated");
    });
  });
});
