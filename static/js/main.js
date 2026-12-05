document.addEventListener("DOMContentLoaded", function () {
  // Mobile sidebar toggle
  const sidebarToggle = document.getElementById("sidebarToggleBtn");
  const sidebar = document.getElementById("eduSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");

  if (sidebarToggle && sidebar) {
    sidebarToggle.addEventListener("click", function () {
      sidebar.classList.toggle("open");
      if (backdrop) {
        backdrop.classList.toggle("d-none");
      }
    });
  }

  if (backdrop && sidebar) {
    backdrop.addEventListener("click", function () {
      sidebar.classList.remove("open");
      backdrop.classList.add("d-none");
    });
  }

  // Auto-dismiss non-error flash alerts after 5 seconds
  const alerts = document.querySelectorAll(".alert.auto-dismiss");
  alerts.forEach(function (el) {
    setTimeout(function () {
      if (typeof bootstrap !== "undefined" && bootstrap.Alert) {
        const bsAlert = bootstrap.Alert.getOrCreateInstance(el);
        bsAlert.close();
      }
    }, 5000);
  });

  // Confirm dialogs for destructive actions
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      const msg = form.getAttribute("data-confirm") || "Are you sure?";
      if (!window.confirm(msg)) {
        e.preventDefault();
      }
    });
  });

  // Registration role-specific field visibility
  const roleSelect = document.getElementById("registerRoleSelect");
  const studentFields = document.getElementById("studentRegisterFields");
  const teacherFields = document.getElementById("teacherRegisterFields");

  function syncRoleFields() {
    if (!roleSelect || !studentFields || !teacherFields) return;
    const isTeacher = roleSelect.value === "teacher";
    studentFields.classList.toggle("d-none", isTeacher);
    teacherFields.classList.toggle("d-none", !isTeacher);
  }

  if (roleSelect) {
    syncRoleFields();
    roleSelect.addEventListener("change", syncRoleFields);
  }

  // Peer tutor request modal wiring
  document.querySelectorAll("[data-tutor-modal-btn]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const profileId = btn.getAttribute("data-profile-id");
      const tutorName = btn.getAttribute("data-tutor-name");
      const subjectName = btn.getAttribute("data-subject-name");

      const idInput = document.getElementById("req_tutor_profile_id");
      const labelEl = document.getElementById("tutorRequestTargetLabel");
      if (idInput) idInput.value = profileId;
      if (labelEl) labelEl.textContent = tutorName + " (" + subjectName + ")";
    });
  });
});
