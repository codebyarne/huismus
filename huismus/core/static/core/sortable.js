// SPDX-FileCopyrightText: 2026 Huismus contributors
// SPDX-License-Identifier: AGPL-3.0-or-later

// Putting a list in your own order (issues #427 and #428): drag an item by
// its grip, or press its arrows. Progressive enhancement only: without this
// file the arrows are plain POSTs and the grips are hidden (huismus.css).
//
// Markup:
//   <… data-sortable [data-sortable-url="…"]>   the list
//     <… data-sortable-item data-id="…">        one item
//       <… data-sortable-grip>                  what you drag
//       <button data-move="-1">, data-move="1"  the arrows
//
// After a change the list gets a "sortable:change" event, with the items'
// data-id values in their new order as event.detail. With data-sortable-url
// that order is also POSTed there as volgorde=<id>, one per item. When that
// fails (another tab changed the list, or Huismus can't be reached) the items
// go back to the last stored order, and the <template> named in
// data-sortable-failed is shown as a toast. This file only moves elements: it
// never computes an amount.

const items = (list) => [...list.querySelectorAll(":scope > [data-sortable-item]")];

// The order the server has, per list: where a failed save goes back to.
const stored = new WeakMap();

function enhance(root) {
  for (const list of root.querySelectorAll("[data-sortable]")) {
    list.classList.add("is-sortable");
    stored.set(list, items(list).map((item) => item.dataset.id));
    showArrows(list);
  }
}
enhance(document);
// A page reached through hx-boost doesn't run this module again.
document.addEventListener("htmx:load", (event) => enhance(event.target));

// The first item can't go up, the last can't go down.
function showArrows(list) {
  const all = items(list);
  all.forEach((item, index) => {
    for (const button of item.querySelectorAll("[data-move]")) {
      const up = button.dataset.move === "-1";
      button.disabled = up ? index === 0 : index === all.length - 1;
    }
  });
}

function failed(list) {
  const order = stored.get(list) ?? [];
  const byId = new Map(items(list).map((item) => [item.dataset.id, item]));
  for (const id of order) if (byId.has(id)) list.append(byId.get(id));
  showArrows(list);
  const template = document.getElementById(list.dataset.sortableFailed ?? "");
  if (template) document.getElementById("toasts")?.append(template.content.cloneNode(true));
}

function changed(list) {
  showArrows(list);
  const ids = items(list).map((item) => item.dataset.id);
  list.dispatchEvent(new CustomEvent("sortable:change", { bubbles: true, detail: ids }));
  if (!list.dataset.sortableUrl) return;
  const body = new FormData();
  for (const id of ids) body.append("volgorde", id);
  const token = JSON.parse(document.body.getAttribute("hx-headers") || "{}")["X-CSRFToken"];
  fetch(list.dataset.sortableUrl, {
    method: "POST",
    body,
    headers: token ? { "X-CSRFToken": token } : {},
    credentials: "same-origin",
  })
    .then((response) => {
      if (response.ok) stored.set(list, ids);
      else failed(list);
    })
    .catch(() => failed(list));
}

function flash(item) {
  item.classList.remove("is-moved");
  void item.offsetWidth; // restart the animation
  item.classList.add("is-moved");
}

// An arrow: one place up or down, and the focus stays on an arrow of the
// item that moved, so pressing Enter again moves it further.
document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-move]");
  const list = button?.closest("[data-sortable].is-sortable");
  if (!list || button.disabled) return;
  event.preventDefault();
  const item = button.closest("[data-sortable-item]");
  const neighbour = button.dataset.move === "-1" ? item.previousElementSibling : item.nextElementSibling;
  if (!neighbour?.matches("[data-sortable-item]")) return;
  if (button.dataset.move === "-1") neighbour.before(item);
  else neighbour.after(item);
  changed(list);
  flash(item);
  const other = item.querySelector(`[data-move="${button.dataset.move === "-1" ? "1" : "-1"}"]`);
  (button.disabled ? other : button).focus();
});

// Dragging, with a mouse, a finger or a pen (pointer events, so a phone
// works too). The item follows the pointer; passing the middle of a
// neighbour swaps the two.
let drag = null;

document.addEventListener("pointerdown", (event) => {
  const grip = event.target.closest("[data-sortable-grip]");
  const list = grip?.closest("[data-sortable].is-sortable");
  if (!list || event.button !== 0) return;
  event.preventDefault();
  const item = grip.closest("[data-sortable-item]");
  const before = items(list).map((element) => element.dataset.id).join();
  drag = { list, item, grip, startY: event.clientY, before, pointer: event.pointerId };
  grip.setPointerCapture(event.pointerId);
  item.classList.add("is-dragging");
  document.body.classList.add("is-dragging");
});

document.addEventListener("pointermove", (event) => {
  if (!drag || event.pointerId !== drag.pointer) return;
  const { item } = drag;
  const previous = item.previousElementSibling;
  const next = item.nextElementSibling;
  const box = item.getBoundingClientRect();
  if (previous?.matches("[data-sortable-item]")) {
    const other = previous.getBoundingClientRect();
    if (box.top + (event.clientY - drag.startY) - offset(item) < other.top + other.height / 2) {
      previous.before(item);
      drag.startY -= other.height;
    }
  }
  if (next?.matches("[data-sortable-item]")) {
    const other = next.getBoundingClientRect();
    if (box.bottom + (event.clientY - drag.startY) - offset(item) > other.top + other.height / 2) {
      next.after(item);
      drag.startY += other.height;
    }
  }
  item.style.transform = `translateY(${event.clientY - drag.startY}px)`;
  // Near the top or bottom of the screen: scroll along.
  const edge = 48;
  if (event.clientY < edge) window.scrollBy(0, -12);
  else if (event.clientY > window.innerHeight - edge) window.scrollBy(0, 12);
});

// How far the item is shifted now, to get its place without the shift.
const offset = (item) => Number.parseFloat(item.style.transform.replace(/[^-\d.]/g, "")) || 0;

function drop(event) {
  if (!drag || event.pointerId !== drag.pointer) return;
  const { list, item, before } = drag;
  drag = null;
  item.style.transform = "";
  item.classList.remove("is-dragging");
  document.body.classList.remove("is-dragging");
  if (items(list).map((element) => element.dataset.id).join() !== before) {
    changed(list);
    flash(item);
  }
}
document.addEventListener("pointerup", drop);
document.addEventListener("pointercancel", drop);
