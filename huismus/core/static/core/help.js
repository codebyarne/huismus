// SPDX-FileCopyrightText: 2026 Huismus contributors
// SPDX-License-Identifier: AGPL-3.0-or-later
// Searching the help, in the app and on the site (huismus/core/help_search.py).
// Without this script there is no search field and every topic is just in the
// list. The browser searches in one file of Huismus itself: what you type goes
// nowhere.

const MOST = 8;

// Lower case and without accents, letters and digits only; as long as the
// original, so a place in one is the same place in the other.
const plain = (text) =>
  Array.from(text, (c) => {
    const letter = c.normalize("NFD")[0].toLowerCase();
    return /[a-z0-9]/.test(letter) ? letter : " ".repeat(c.length);
  }).join("");

// "computers" also finds "computer", "facturen" also "factuur".
const stem = (word) => {
  if (word.length < 5) return word;
  const short = word.replace(/(en|s)$/, "");
  return short.length < 4 ? word : short;
};
const DUTCH_PLURAL = [[/uren$/, "uur"], [/elen$/, "eel"], [/enen$/, "een"], [/alen$/, "aal"]];

function forms(word, words) {
  const found = new Set([stem(word)]);
  for (const [ending, single] of DUTCH_PLURAL) {
    if (ending.test(word)) found.add(word.replace(ending, single));
  }
  for (const key of [word, stem(word), word.replace(/(jes|s)$/, "")]) {
    if (Object.hasOwn(words, key)) words[key].forEach((other) => found.add(other));
  }
  return [...found];
}

// Where a word starts with one of the forms; else, for a longer one, anywhere
// ("herinnering" in "betalingsherinnering").
function place(text, wanted) {
  for (const form of wanted) {
    const at = ` ${text}`.indexOf(` ${form}`);
    // What you typed yourself counts for more than a word that means the same.
    if (at >= 0) return { at, length: form.length, weight: form === wanted[0] ? 1 : 0.7 };
  }
  for (const form of wanted) {
    const at = form.length > 4 ? text.indexOf(form) : -1;
    if (at >= 0) return { at, length: form.length, weight: 0.5 };
  }
  return null;
}

function search(index, query) {
  const typed = plain(query).split(" ").filter((word) => word.length > 1);
  const telling = typed.filter((word) => !index.skipped.includes(word));
  const asked = (telling.length ? telling : typed).map((word) => forms(word, index.words));
  if (!asked.length) return [];
  // The words next to each other: "twee computers" in "een tweede computer".
  const together = new RegExp(asked.map((f) => `\\b(?:${f.join("|")})[a-z0-9]*`).join(" +"));
  const results = [];
  for (const topic of index.topics) {
    topic.plain ??= plain(topic.title);
    for (const part of topic.parts) {
      part.plain ??= [plain(part[0]), plain(part[2])];
      let score = 0;
      let hits = 0;
      const places = [];
      for (const wanted of asked) {
        const heading = place(part.plain[0], wanted);
        const title = place(topic.plain, wanted);
        const text = place(part.plain[1], wanted);
        if (heading || title || text) hits += 1;
        score += 10 * (heading?.weight ?? 0) + 5 * (title?.weight ?? 0) + 3 * (text?.weight ?? 0);
        if (text) places.push(text);
      }
      if (asked.length > 1 && part.plain.some((text) => together.test(text))) score += 8;
      // The start of a page before a part of it.
      if (!part[1]) score += 1;
      // What a release brought: only when nothing explains it better.
      if (topic.history) score /= 3;
      if (hits) results.push({ topic, part, places, hits, score });
    }
  }
  // Only the parts with most of the words: with "factuur periodiek" a part
  // about both, not every part about an invoice.
  const best = Math.max(0, ...results.map((r) => r.hits));
  return results.filter((r) => r.hits === best).sort((a, b) => b.score - a.score);
}

const make = (tag, className, text) => {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text) element.textContent = text;
  return element;
};

// A piece of the text around the first word found, the words found marked.
function snippet({ part, places }) {
  const text = part[2];
  const line = make("span", "hit-text");
  const first = places.length ? Math.min(...places.map((p) => p.at)) : 0;
  const sentence = text.lastIndexOf(". ", first);
  let from = sentence < 0 ? 0 : sentence + 2;
  if (first - from > 60) from = text.indexOf(" ", first - 60) + 1;
  let to = Math.min(text.length, from + 130);
  if (to < text.length) to = Math.max(text.lastIndexOf(" ", to), first + 1);
  let at = from;
  if (from > 0 && from !== sentence + 2) line.append("… ");
  for (const { at: start, length } of [...places].sort((a, b) => a.at - b.at)) {
    if (start < at || start + length > to) continue;
    // The whole word, not only the part you typed.
    const rest = text.slice(start + length).search(/[^\p{L}\p{N}]/u);
    const end = rest < 0 ? text.length : start + length + rest;
    line.append(text.slice(at, start), make("mark", "", text.slice(start, end)));
    at = end;
  }
  line.append(text.slice(at, Math.max(at, to)), to < text.length ? " …" : "");
  return line;
}

function start(box) {
  const input = box.querySelector("input");
  const clear = box.querySelector("button");
  const key = box.querySelector("kbd");
  const list = box.querySelector("[role=listbox]");
  const status = box.querySelector("[role=status]");
  const none = box.querySelector("[data-none]");
  const panel = box.querySelector("[data-results]");
  const section = box.closest(".help-section");
  let index;
  let chosen = 0;
  let shown = ""; // what the results in the list are for

  const load = () => {
    index ??= fetch(box.dataset.helpSearch).then((answer) => {
      if (!answer.ok) throw new Error(answer.status);
      return answer.json();
    });
    return index;
  };

  const choose = (number) => {
    const options = [...list.children];
    chosen = options.length ? (number + options.length) % options.length : 0;
    options.forEach((o, n) => o.setAttribute("aria-selected", String(n === chosen)));
    if (options.length) {
      input.setAttribute("aria-activedescendant", options[chosen].id);
      options[chosen].scrollIntoView({ block: "nearest" });
    } else {
      input.removeAttribute("aria-activedescendant");
    }
  };

  const close = () => {
    panel.hidden = true;
    section.classList.remove("searching", "found");
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  };

  const show = async () => {
    const query = input.value.trim();
    clear.hidden = !input.value;
    if (key) key.hidden = Boolean(input.value);
    if (query.length < 2) return close();
    let data;
    try {
      data = await load();
    } catch {
      index = undefined; // the next letter tries again
      list.replaceChildren();
      none.hidden = true;
      status.textContent = box.dataset.failed;
      panel.hidden = false;
      return undefined;
    }
    if (query !== input.value.trim()) return undefined; // typed on meanwhile
    const results = search(data, query);
    shown = query;
    list.replaceChildren(
      ...results.slice(0, MOST).map((result, n) => {
        const { topic, part } = result;
        const option = make("a", "hit");
        option.id = `hit-${n}`;
        option.setAttribute("role", "option");
        option.tabIndex = -1;
        option.href = topic.url + (part[1] ? `#${part[1]}` : "");
        option.append(make("span", "hit-title", part[0]));
        if (part[1]) option.append(make("span", "hit-topic", topic.title));
        option.append(snippet(result));
        return option;
      }),
    );
    const { one, many, more, nothing } = box.dataset;
    let countLine = many;
    if (!results.length) countLine = nothing;
    else if (results.length === 1) countLine = one;
    else if (results.length > MOST) countLine = more;
    status.textContent = countLine
      .replace("#q", () => query)
      .replace("#most", MOST)
      .replace("#n", results.length);
    status.classList.toggle("none", !results.length);
    none.hidden = Boolean(results.length);
    panel.hidden = false;
    section.classList.add("searching");
    section.classList.toggle("found", Boolean(results.length));
    input.setAttribute("aria-expanded", String(Boolean(results.length)));
    list.hidden = !results.length;
    choose(0);
    return undefined;
  };

  // htmx puts back a page you return to as you left it, results and all.
  close();
  // Enter right after typing can come before the file has: wait for the results.
  const open = async () => {
    if (shown !== input.value.trim()) await show();
    if (shown === input.value.trim() && !panel.hidden) list.children[chosen]?.click();
  };

  box.hidden = false;
  input.addEventListener("focus", () => load().catch(() => (index = undefined)), { once: true });
  input.addEventListener("focus", () => panel.hidden && input.value && show());
  input.addEventListener("input", show);
  clear.addEventListener("click", () => {
    input.value = "";
    show();
    input.focus();
  });
  input.addEventListener("keydown", (event) => {
    if (event.isComposing) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      choose(chosen + (event.key === "ArrowDown" ? 1 : -1));
    } else if (event.key === "Enter") {
      open();
    } else if (event.key === "Escape") {
      event.preventDefault();
      if (panel.hidden) input.value = "";
      close();
      clear.hidden = !input.value;
      if (key) key.hidden = Boolean(input.value);
    }
  });
  // A result on the page you are on only jumps: put the list away.
  list.addEventListener("click", close);
  box.addEventListener("focusout", (event) => {
    if (event.relatedTarget && !box.contains(event.relatedTarget)) close();
  });
  return { box, input, close };
}

// In the app a link swaps the page and this script runs on (hx-boost), so what
// listens to the whole document is here once, for the field now on the page.
let field = null;
document.addEventListener("click", (event) => {
  if (field && !field.box.contains(event.target)) field.close();
});
document.addEventListener("keydown", (event) => {
  const typing = event.target.closest?.("input, textarea, select, [contenteditable]");
  if (event.key !== "/" || typing || event.ctrlKey || event.metaKey || event.altKey) return;
  if (!field) return;
  event.preventDefault();
  field.input.focus();
  field.input.select();
});

// "Op deze pagina": the heading you are reading.
let links = [];
let headings = [];
function mark() {
  let here = headings.filter((h) => h.getBoundingClientRect().top < 160).length - 1;
  // At the end of the page the last headings can't reach the top any more: then
  // the one you jumped to counts, or else the last.
  const page = document.documentElement;
  if (page.scrollTop > 0 && page.scrollTop + window.innerHeight >= page.scrollHeight - 2) {
    const jumped = headings.findIndex((h) => h.id === decodeURIComponent(location.hash.slice(1)));
    here = jumped > here ? jumped : headings.length - 1;
  }
  links.forEach((a, n) => {
    if (n === here) a.setAttribute("aria-current", "true");
    else a.removeAttribute("aria-current");
  });
}
document.addEventListener("scroll", mark, { passive: true });

function enhance() {
  const box = document.querySelector("[data-help-search]");
  if (!box) field = null;
  else if (box !== field?.box) field = start(box);
  links = [...document.querySelectorAll(".help-contents a")];
  headings = links.map((a) => document.getElementById(decodeURIComponent(a.hash.slice(1))));
  mark();
}
enhance();
document.addEventListener("htmx:load", enhance);
