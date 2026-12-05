(() => {
  "use strict";

  const STOCK = "input[id$='-Field_F2_NewQuantity']";
  const PANEL = '[data-testid="task-tab-content"]';
  // Camunda 8.10.9 TaskDetailsForm renders this button outside the Form.js form.
  const COMPLETE = '[data-testid="embedded-form"] footer button[type="submit"]';
  let submission = 0;

  function visible(element) {
    if (!element.isConnected || element.closest('[hidden], [inert], [aria-hidden="true"]')) return false;
    const style = getComputedStyle(element);
    return style.display !== "none" && style.visibility !== "hidden" &&
      style.visibility !== "collapse" && element.getClientRects().length > 0;
  }

  function editable(input) {
    return visible(input) && !input.matches(":disabled") && !input.readOnly &&
      input.getAttribute("aria-disabled") !== "true" && input.getAttribute("aria-readonly") !== "true";
  }

  function context(element) {
    const panel = element.closest(PANEL);
    if (!panel) return null;
    const inputs = [...panel.querySelectorAll(STOCK)].filter(editable);
    return inputs.length === 1 ? { panel, input: inputs[0] } : null;
  }

  function describedError(input, panel) {
    const errorId = input.id + "-error-message";
    const descriptions = (input.getAttribute("aria-describedby") || "").split(/\s+/);
    const error = document.getElementById(errorId);
    return descriptions.includes(errorId) && error && panel.contains(error) &&
      error.textContent.trim() !== "" && visible(error);
  }

  function afterValidation(state, trigger) {
    const ticket = ++submission;
    const initialFocus = document.activeElement;
    const route = location.href;
    const deadline = performance.now() + 750;
    let frames = 0;

    function check() {
      const { panel, input } = state;
      if (ticket !== submission || location.href !== route || !panel.isConnected ||
          !panel.contains(input) || !editable(input)) return;
      const active = document.activeElement;
      // Respect a user or the renderer moving focus to another control.
      if (active !== initialFocus && active !== trigger && active !== input && active !== document.body) return;
      if (++frames >= 2 && input.getAttribute("aria-invalid") === "true" && describedError(input, panel)) {
        if (active !== input) input.focus();
        return;
      }
      if (performance.now() < deadline) requestAnimationFrame(check);
    }

    requestAnimationFrame(check);
  }

  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    const state = context(form);
    if (state && form.contains(state.input)) afterValidation(state, event.submitter || form);
  }, true);

  document.addEventListener("click", (event) => {
    if (!(event.target instanceof Element)) return;
    const button = event.target.closest("button");
    if (!button || !button.matches(COMPLETE) || button.disabled) return;
    const state = context(button);
    if (!state || button.closest("form") ||
        button.closest('[data-testid="embedded-form"]') !==
        state.input.closest('[data-testid="embedded-form"]')) return;
    afterValidation(state, button);
  }, true);
})();
