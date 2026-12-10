document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".slot-form").forEach((form) => {
    const specialtySelect = form.querySelector(".slot-specialty");
    const dateInput = form.querySelector(".slot-date");
    const timeSelect = form.querySelector(".slot-time");
    if (!dateInput || !timeSelect) return;

    const refreshSlots = async () => {
      const specialtyId = specialtySelect ? specialtySelect.value : form.dataset.specialty;
      timeSelect.replaceChildren(new Option("Buscando horarios...", ""));
      timeSelect.disabled = true;
      if (!specialtyId || !dateInput.value) {
        timeSelect.replaceChildren(new Option("Selecciona especialidad y fecha", ""));
        return;
      }

      const params = new URLSearchParams({
        especialidad: specialtyId,
        fecha: dateInput.value
      });
      if (form.dataset.appointment) params.set("cita", form.dataset.appointment);

      try {
        const response = await fetch(`/api/horarios?${params.toString()}`, {
          headers: { Accept: "application/json" }
        });
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || "No fue posible consultar los horarios.");
        if (!result.slots.length) {
          timeSelect.replaceChildren(new Option("No hay horarios disponibles", ""));
          return;
        }
        timeSelect.replaceChildren(
          new Option("Selecciona un horario", ""),
          ...result.slots.map((slot) => new Option(slot, slot))
        );
        timeSelect.disabled = false;
      } catch (error) {
        timeSelect.replaceChildren(new Option(error.message, ""));
      }
    };

    specialtySelect?.addEventListener("change", refreshSlots);
    dateInput.addEventListener("change", refreshSlots);
  });
});
