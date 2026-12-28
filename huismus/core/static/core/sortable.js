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
//       <input data-sortable-position>          optional: gets the item's place, 1, 2, …
//
// After a change, with data-sortable-url, the items' data-id values are
// POSTed there in their new order as volgorde=<id>, one per item. When that
// fails (another tab changed the list, or Huismus can't be reached) the items
// go back to the last stored order, and the <template> named in
// data-sortable-failed is shown as a toast. This file only moves elements: it
// never computes an amount.

const items = (list) => [...list.querySelectorAll(":scope > [data-sortable-item]")];

// The order the server has, per list: where a failed save goes back to.
const stored = new WeakMap();

function enhance(root) {
  for (const list of root.querySelectorAll("[data-sortable]")) {
    if (list.classList.contains("is-sortable")) continue;
    list.classList.add("is-sortable");
    stored.set(list, items(list).map((item) => item.dataset.id));
    showArrows(list);
    // A line added by "Regel toevoegen" (app.js) or removed: the arrows of
    // the first and the last follow.
    new MutationObserver(() => showArrows(list)).observe(list, { childList: true });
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
  items(list).forEach((item, index) => {
    const position = item.querySelector("[data-sortable-position]");
    if (position) position.value = index + 1;
  });
  // In the editor a new order is a change like any other (#428): the live
  // totals in edit.html (hx-trigger "change" on .doc-stage) hear it as they
  // would hear a typed field.
  if (list.querySelector("[data-sortable-position]")) {
    list.dispatchEvent(new Event("change", { bubbles: true }));
  }
  if (!list.dataset.sortableUrl) return;
  waiting.set(list, items(list).map((item) => item.dataset.id));
  if (!saving.has(list)) save(list);
}

// One save at a time per list. Two at once can reach the server in the wrong
// order, and then the older one is what stays. A change during a save waits,
// and only the newest one is sent.
const waiting = new WeakMap();
const saving = new WeakSet();

async function save(list) {
  saving.add(list);
  while (waiting.has(list)) {
    const ids = waiting.get(list);
    waiting.delete(list);
    if (await post(list, ids)) {
      stored.set(list, ids);
    } else {
      waiting.delete(list);
      failed(list);
    }
  }
  saving.delete(list);
}

async function post(list, ids) {
  const body = new FormData();
  for (const id of ids) body.append("volgorde", id);
  const token = JSON.parse(document.body.getAttribute("hx-headers") || "{}")["X-CSRFToken"];
  try {
    const response = await fetch(list.dataset.sortableUrl, {
      method: "POST",
      body,
      headers: token ? { "X-CSRFToken": token } : {},
      credentials: "same-origin",
    });
    return response.ok;
  } catch {
    return false; // Huismus can't be reached
  }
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
  // At the top (or the bottom) this arrow can't go further: the other one.
  const atTheEnd = button.dataset.move === "-1" ? item === items(list)[0] : item === items(list).at(-1);
  const other = item.querySelector(`[data-move="${-button.dataset.move}"]`);
  (atTheEnd ? other : button).focus();
});

// Dragging, with a mouse, a finger or a pen (pointer events, so a phone
// works too). The item swaps places with a neighbour as soon as the pointer
// passes that neighbour's middle; a transform then draws the item under the
// pointer, where the user holds it. The transform is only for the eye: every
// measurement is made with it off.
let drag = null;

const middle = (element) => {
  const box = element.getBoundingClientRect();
  return box.top + box.height / 2;
};

document.addEventListener("pointerdown", (event) => {
  const grip = event.target.closest("[data-sortable-grip]");
  const list = grip?.closest("[data-sortable].is-sortable");
  if (!list || event.button !== 0) return;
  event.preventDefault();
  const item = grip.closest("[data-sortable-item]");
  const before = items(list).map((element) => element.dataset.id).join();
  // Where in the item the pointer took hold, so the item doesn't jump.
  const hold = event.clientY - item.getBoundingClientRect().top;
  drag = { list, item, hold, before, pointer: event.pointerId };
  grip.setPointerCapture(event.pointerId);
  item.classList.add("is-dragging");
  document.body.classList.add("is-dragging");
});

document.addEventListener("pointermove", (event) => {
  if (!drag || event.pointerId !== drag.pointer) return;
  const { item } = drag;
  item.style.transform = "";
  const previous = item.previousElementSibling;
  const next = item.nextElementSibling;
  if (previous?.matches("[data-sortable-item]") && event.clientY < middle(previous)) {
    previous.before(item);
  } else if (next?.matches("[data-sortable-item]") && event.clientY > middle(next)) {
    next.after(item);
  }
  const shift = event.clientY - drag.hold - item.getBoundingClientRect().top;
  item.style.transform = `translateY(${shift}px)`;
  // Near the top or bottom of the screen: scroll along.
  const edge = 48;
  if (event.clientY < edge) window.scrollBy(0, -12);
  else if (event.clientY > window.innerHeight - edge) window.scrollBy(0, 12);
});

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
